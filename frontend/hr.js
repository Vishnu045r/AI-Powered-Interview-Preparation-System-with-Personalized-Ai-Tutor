// HR-only state. Every voice callback belongs to one question and one generation.
const HR_ENGLISH = "en-IN";
const elHR = id => document.getElementById(id);
let activeHR = null, uploadHR = null, startHR = null;
const hrInput = () => elHR("hr-answer-input");
function statusHR(message, live=false) {
  elHR("hr-ai-status-badge").textContent=message;
  elHR("hr-ai-status-badge").className="badge "+(live?"green":"amber");
  elHR("hr-speech-live-indicator").style.display=live?"flex":"none";
  elHR("hr-speech-btn").textContent=live?"Stop listening":"Start / retry mic";
  elHR("hr-speech-btn").classList.toggle("mic-live-pulse",live);
  elHR("hr-ai-avatar").classList.toggle("speaking",message==="Speaking…");
}
function stopVoice(h) {
  ++h.generation;
  clearTimeout(h.timer);
  clearTimeout(h.deadline);
  const rec=h.rec;
  h.rec=null;
  if(rec) { try { rec.abort(); } catch {} }
  if(h.utterance) {
    h.utterance=null;
    window.speechSynthesis?.cancel();
  }
}
function leaveHR(){
  const h=activeHR;
  activeHR=null;
  if(h) { stopVoice(h); h.request?.abort(); }
}
function listenHR(h, attempt=0) {
  if(activeHR!==h || h.busy || h.saved || h.rec || h.utterance) return;
  const SR=window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR || !window.isSecureContext) {
    statusHR("Type your answer");
    elHR("hr-ai-sub").textContent="Voice needs a supported browser on HTTPS or localhost.";
    return;
  }
  if(window.speechSynthesis?.speaking) { statusHR("Wait for narration, then retry mic"); return; }
  const generation=++h.generation;
  const valid=()=>activeHR===h && h.generation===generation;
  const base=hrInput().value.trim();
  const problem=message=>{
    if(!valid()) return;
    stopVoice(h);
    statusHR("Mic paused");
    elHR("hr-ai-sub").textContent=message+" Type your answer or retry the mic.";
  };
  const restart=()=>{
    if(!valid()) return;
    stopVoice(h);
    const ticket=h.generation;
    if(attempt>=2) {statusHR("Mic paused · retry or type"); return;}
    statusHR("Reconnecting mic…");
    h.timer=setTimeout(()=>{if(activeHR===h && h.generation===ticket)listenHR(h,attempt+1);},650);
  };
  try {
    const r=h.rec=new SR();
    r.lang=currentSession.recognitionLocale || HR_ENGLISH;
    r.continuous=true;
    r.interimResults=true;
    statusHR("Starting mic…");
    elHR("hr-ai-sub").textContent="Allow microphone access if prompted. Check the transcript before submitting.";
    h.timer=setTimeout(()=>problem("No microphone response."),16000);
    r.onstart=()=>{
      if(!valid()) return;
      clearTimeout(h.timer);
      statusHR("Listening",true);
      h.deadline=setTimeout(()=>problem("Listening paused after three minutes."),180000);
    };
    r.onresult=e=>{
      if(!valid()) return;
      const final=[], pending=[];
      for(const result of Array.from(e.results)){
        (result.isFinal?final:pending).push(result[0].transcript.trim());
      }
      hrInput().value=[base,...final,...pending].filter(Boolean).join(" ");
      elHR("hr-ai-sub").textContent=pending.length?"Transcribing…":"Review your words and submit when ready.";
    };
    r.onerror=e=>{
      if(!valid()) return;
      if(e.error==="no-speech") return restart();
      if(e.error==="language-not-supported" && r.lang===HR_ENGLISH){
        // Remember the fallback for this interview only. Ignore the old recognizer's end event.
        currentSession.recognitionLocale="en-US";
        stopVoice(h);
        const ticket=h.generation;
        statusHR("Reconnecting mic...");
        h.timer=setTimeout(()=>{
          if(activeHR===h && h.generation===ticket) listenHR(h,attempt);
        },250);
        return;
      }
      const messages={"not-allowed":"Microphone permission denied. Check site permissions.",
        "service-not-allowed":"Browser speech service unavailable.",
        "audio-capture":"No working microphone detected.","network":"Speech service connection failed.",
        "language-not-supported":"English speech recognition is unavailable in this browser."};
      problem(messages[e.error] || "Speech recognition stopped.");
    };
    r.onend=restart;
    r.start();
  } catch { problem("Could not start speech recognition."); }
}
function replayHrQuestion(){
  const h=activeHR;
  if(!h || h.busy || h.saved) return;
  stopVoice(h);
  const generation=h.generation;
  const ready=()=>{
    if(activeHR!==h || h.generation!==generation || !h.utterance)return;
    h.utterance=null;
    clearTimeout(h.deadline);
    statusHR("Ready");
    h.timer=setTimeout(()=>{if(h.generation===generation)listenHR(h);},420);
  };
  elHR("hr-ai-sub").textContent="Read along or type at any time.";
  if(!window.speechSynthesis || !window.SpeechSynthesisUtterance) return listenHR(h);
  const u=h.utterance=new SpeechSynthesisUtterance(h.question.text);
  u.lang=HR_ENGLISH;
  u.onend=ready;
  u.onerror=ready;
  statusHR("Speaking…");
  h.deadline=setTimeout(()=>{
    if(activeHR===h && generation===h.generation){stopVoice(h);statusHR("Narration paused · retry mic or type");}
  },45000);
  try {window.speechSynthesis.speak(u);} catch { ready(); }
}
function toggleHrSpeech(){
  const h=activeHR;
  if(!h || h.busy || h.saved) return;
  const listening=!!h.rec;
  stopVoice(h);
  statusHR("Ready to type");
  if(!listening)listenHR(h);
}
function typeHR(){
  if(activeHR && !activeHR.busy && !activeHR.saved){
    stopVoice(activeHR);
    statusHR("Typing");
    elHR("hr-ai-sub").textContent="Your draft stays here until you submit.";
  }
}
function clearHrDialogue(){
  if(activeHR && !activeHR.busy && !activeHR.saved){typeHR();hrInput().value="";}
}
function controlsHR(h){
  const locked=h.busy || h.saved;
  for(const id of ["hr-speech-btn","hr-answer-input","hr-repeat","hr-clear"])elHR(id).disabled=locked;
  elHR("hr-submit-btn").disabled=h.busy;
  elHR("hr-submit-btn").textContent=h.busy?"Processing…":h.saved?"Retry next step":"Submit response";
  elHR("hr-end").disabled=!!h.ending;
}
function renderHrQuestion(){
  leaveHR();
  const q=currentSession.questions[currentQIndex];
  const h=activeHR={question:q,session:currentSession.id,generation:0,busy:false,saved:false};
  elHR("hr-title").textContent=currentSession.role+" — AI Interview Mode";
  elHR("hr-meta").textContent=currentSession.company+" · "+currentSession.difficulty+" · Original practice questions";
  elHR("hr-progress-pill").textContent="Question "+(currentQIndex+1)+" of "+currentSession.num_questions;
  elHR("hr-topic").textContent=q.topic;
  elHR("hr-question-text").textContent=q.text;
  hrInput().value="";
  controlsHR(h);
  replayHrQuestion();
}
async function postHR(path,payload,controller,limit=20000){
  const timer=setTimeout(()=>controller.abort(),limit);
  try{
    const res=await authedFetch("/api/interview/"+path,{method:"POST",signal:controller.signal,
      headers:{"Content-Type":"application/json"},body:payload?JSON.stringify(payload):undefined});
    const data=await res.json();
    if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Check your interview settings.");
    return data;
  } finally { clearTimeout(timer); }
}
function errorHR(h,error){
  if(activeHR!==h)return;
  h.busy=h.ending=false;
  controlsHR(h);
  statusHR("Request interrupted");
  elHR("hr-ai-sub").textContent=(error.name==="AbortError"?"Request timed out.":error.message)+" Retry when ready.";
}
async function completeHR(h,early){
  if(activeHR!==h || h.ending)return;
  h.busy=h.ending=true;
  stopVoice(h);
  controlsHR(h);
  statusHR("Preparing final report…");
  const request=h.request=new AbortController();
  try{
    const report=await postHR(h.session+"/complete"+(early?"?early=true":""),null,request);
    if(activeHR!==h)return;
    leaveHR();
    showHRReport(report);
  }catch(e){if(h.request===request)errorHR(h,e);}
}
async function endHR(){
  const h=activeHR;
  if(!h || h.ending || !confirm("End this interview? Only submitted answers are graded. Any unsent draft will be discarded."))return;
  stopVoice(h);
  // Let a submitted answer finish saving before closing. Cancel only a pending next question.
  if(h.saving){
    h.endRequested=true;
    elHR("hr-end").disabled=true;
    statusHR("Finishing save…");
    return;
  }
  h.request?.abort();
  await completeHR(h,true);
}
async function submitHrAnswer(){
  const h=activeHR;
  if(!h || h.busy)return;
  const answer=hrInput().value.trim();
  if(!answer && !h.saved){elHR("hr-ai-sub").textContent="Speak or type an answer before submitting.";return;}
  h.busy=true;
  stopVoice(h);
  controlsHR(h);
  statusHR("Saving answer…");
  const request=h.request=new AbortController();
  try{
    if(!h.saved){
      h.saving=true;
      const receipt=await postHR("answer",{question_id:h.question.id,answer_text:answer},request);
      h.saving=false;
      if(activeHR!==h)return;
      if(!receipt.saved || receipt.question_id!==h.question.id)throw Error("Could not verify the saved answer.");
      h.saved=true;
    }
    if(h.endRequested || currentQIndex+1===currentSession.num_questions)return completeHR(h,!!h.endRequested);
    statusHR("Loading next question…");
    const data=await postHR(h.session+"/next",null,request);
    if(activeHR!==h || h.ending)return;
    const next=data.question;
    if(!next || next.order_index!==currentQIndex+1 || currentSession.questions.some(q=>q.id===next.id || q.text===next.text))
      throw Error("Unexpected question sequence.");
    currentSession.questions.push(next);
    currentQIndex++;
    renderHrQuestion();
  }catch(e){
    h.saving=false;
    h.endRequested=false;
    if(h.request===request)errorHR(h,e);
  }
}
function showHRReport(r){
  const esc=_techEscapeHtml;
  const scores=d=>Object.entries(d||{}).map(([k,v])=>'<span class="badge">'+esc(k)+' '+v+'/10</span>').join(" ");
  const cards=r.answers.map((a,i)=>'<article class="card" style="margin:14px 0"><strong>'+(i+1)+'. '+esc(a.question)+'</strong> · '+a.score+'/10<p>'+esc(a.answer)+'</p>'+scores(a.dimensions)+
    '<p>'+esc(a.feedback)+'</p><p><b>Strengths</b> · '+esc(a.strengths)+'</p><p><b>Next step</b> · '+esc(a.improvement_tip)+'</p><p><b>Improved answer outline</b> · '+esc(a.suggested_answer)+'</p></article>').join("");
  const links=r.answered ? roadmapMarkup(r.roadmap,"session-"+r.session_id) : "";
  elHR("results-content").innerHTML='<div class="card"><h2>'+esc(r.role)+' · AI Interview Mode · '+(r.status==="completed"?"Completed":"Ended early")+'</h2><p>'+r.asked+' asked · '+r.answered+' answered · '+r.planned+' planned</p>'+
    (r.answered?'<h2>Overall practice score '+r.overall_score+'/10</h2>'+scores(r.dimensions)+'<p class="hint">'+esc(r.criteria)+'</p>':'<p>No submitted answers. No score calculated.</p>')+
    '</div>'+cards+(links?'<div class="card"><h3>Recommended practice</h3>'+links+'<button class="btn" onclick="downloadInterviewReportPdf('+Number(r.session_id)+')">Download summary PDF</button></div>':'')+
    '<button class="btn secondary" onclick="switchView(\'dashboard\')">Back to dashboard</button>';
  switchView("results");
}
async function openHRReport(id){
  try{
    const res=await authedFetch("/api/interview/"+id+"/report");
    if(!res.ok)throw Error("Unable to load this report.");
    showHRReport(await res.json());
  }catch(e){alert(e.message);}
}
function renderProfileReview(data){
  const box=elHR("setup-resume-preview");
  box.replaceChildren();
  const note=document.createElement("p");
  note.className="hint";
  note.textContent="Review and correct these details for this interview. Separate skills and subjects with commas.";
  box.append(note);
  function field(label,id,value,multi=false){
    const caption=document.createElement("label");
    caption.htmlFor=id;
    caption.textContent=label;
    const input=document.createElement(multi?"textarea":"input");
    input.id=id;
    input.value=value;
    input.style.width="100%";
    if(multi)input.rows=2;
    else input.maxLength=130;
    box.append(caption,input);
  }
  field("Candidate Name","review-name",data.candidate_name||"");
  field("Technical Skills","review-skills",data.skills.join(", "),true);
  const heading=document.createElement("label");
  heading.textContent="Projects";
  box.append(heading);
  const list=document.createElement("div");
  list.id="review-projects";
  box.append(list);
  function addTitle(title){
    const input=document.createElement("input");
    input.maxLength=130;
    input.setAttribute("aria-label","Project name "+(list.children.length+1));
    input.value=title;
    input.style.marginBottom="6px";
    list.append(input);
  }
  for(const project of data.extracted_projects)addTitle(project.title);
  const add=document.createElement("button");
  add.type="button";
  add.className="btn secondary";
  add.textContent="+ Add project name";
  add.onclick=()=>addTitle("");
  box.append(add);
  if(data.coursework?.length)field("Relevant Coursework","review-courses",data.coursework.join(", "),true);
}
function reviewedProfile(){
  if(!currentResumePreview)return undefined;
  const items=id=>(elHR(id)?.value||"").split(/[,;\n]+/).map(s=>s.trim()).filter(Boolean);
  return {candidate_name:elHR("review-name").value.trim(),skills:items("review-skills"),
    projects:Array.from(elHR("review-projects").children,x=>x.value.trim()),coursework:items("review-courses")};
}
function resetResumeHR(){
  uploadHR?.abort(); uploadHR=null;
  currentResumePreview=null;
  elHR("setup-resume-file").value="";
  elHR("setup-resume-preview").replaceChildren();
  elHR("setup-resume-preview").style.display="none";
  elHR("resume-status-badge").textContent="Optional";
  elHR("start-interview-btn").disabled=!!startHR;
}
async function startConfiguredInterview(){
  if((selectedInterviewMode==="hr" && uploadHR) || startHR || activeHR)return;
  const controller=startHR=new AbortController();
  const btn=elHR("start-interview-btn");
  const original=btn.textContent;
  btn.disabled=true;
  btn.textContent="Preparing interview…";
  elHR("setup-resume-file").disabled=true;
  const mode=selectedInterviewMode;
  try{
    const settings={mode,difficulty:elHR("setup-difficulty").value,num_questions:Number(elHR("setup-num").value)};
    if(mode==="hr"){
      const role=elHR("setup-role").value.trim();
      if(!role)throw Error("Select a target role.");
      Object.assign(settings,{role,company:elHR("setup-company").value.trim(),
        use_resume:!!currentResumePreview,resume_id:currentResumePreview?.id,review:reviewedProfile()});
    }
    const session=await postHR("start",settings,controller);
    if(startHR!==controller)return;
    currentSession=session;
    currentQIndex=0;
    if(mode==="technical"){switchView("interview-tech");renderTechQuestion();}
    else {switchView("interview-hr");renderHrQuestion();}
  }catch(e){if(startHR===controller)alert(e.name==="AbortError"?"Interview start timed out. Please retry.":e.message);}
  finally{
    startHR=null;
    btn.disabled=mode==="hr"&&!!uploadHR;
    btn.textContent=original;
    elHR("setup-resume-file").disabled=false;
  }
}
