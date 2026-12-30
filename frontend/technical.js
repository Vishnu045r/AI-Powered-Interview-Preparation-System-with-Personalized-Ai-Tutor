// One in-memory draft per question and language. Never sent to the coach without an explicit request.
const techEl=id=>document.getElementById("tech-"+id);
const coding={drafts:new Map(),key:null,busy:false,submitted:false,policy:"guided",tools:null};
function resetCoding(){
  coding.drafts.clear();coding.key=null;coding.tools=null;
  stopCoach();coachState.histories={};coachState.qid=null;
  techEl("code-editor").value="";
  techEl("highlight").textContent="";
}
function highlightDraft(){
  const e=techEl("code-editor"),layer=techEl("highlight"),lang=techEl("lang-select").value;
  const words={
    python:"def if elif else for in while return from import class try except and or not is None True False pass break continue range len self",
    java:"import public static private void class new int char boolean String double for while return if else null true false this break continue",
    javascript:"function const let var return if else for while of in new class this null true false async await break continue",
    cpp:"using namespace std include public void int auto double bool for if else return class struct vector string while true false nullptr new break continue"
  };
  const tokens=new Set(words[lang].split(" "));
  const pattern=lang==="python"?/#[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\b\w+\b/g:/\/\/[^\n]*|\/\*[\s\S]*?\*\/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\b\w+\b/g;
  let out="",i=0;
  for(const m of e.value.matchAll(pattern)){
    const x=m[0],color=tokens.has(x)?"#c4a7ff":/^[#\/]/.test(x)?"#90a7ba":/^['"]/.test(x)?"#75dfc3":/^\d/.test(x)?"#ffc571":"";
    out+=_techEscapeHtml(e.value.slice(i,m.index))+(color?'<span style="color:'+color+'">'+_techEscapeHtml(x)+'</span>':_techEscapeHtml(x));
    i=m.index+x.length;
  }
  layer.innerHTML=out+_techEscapeHtml(e.value.slice(i))+"\n";
  layer.scrollTop=e.scrollTop;layer.scrollLeft=e.scrollLeft;
}
function editorInput(){
  if(coding.key)coding.drafts.set(coding.key,techEl("code-editor").value);
  techEl("dryrun-panel").style.display="none";
  highlightDraft();
}
function editorKey(event){
  const e=event.target,k=event.key,a=e.selectionStart,b=e.selectionEnd;
  if(event.ctrlKey||event.altKey||event.metaKey||event.isComposing||e.readOnly)return;
  const pairs={"(":")","[":"]","{":"}"};
  const line=e.value.slice(0,a).split("\n").pop();
  let text,pos;
  if(k==="Tab"&&!event.shiftKey)text="    ";
  else if(k==="Enter")text="\n"+line.match(/^\s*/)[0]+(/[:{]\s*$/.test(line)?"    ":"");
  else if(pairs[k]){text=k+e.value.slice(a,b)+pairs[k];pos=a+1;}
  else if(k.length===1 && ")]}".includes(k) && e.value[a]===k && a===b){event.preventDefault();e.setSelectionRange(a+1,a+1);return;}
  else return;
  event.preventDefault();e.setRangeText(text,a,b,"end");
  if(pos)e.setSelectionRange(pos,pos+b-a);
  editorInput();
}
function onTechLangChange(){
  stopCoach();
  const lang=techEl("lang-select").value,q=currentSession.questions[currentQIndex];
  const e=techEl("code-editor");
  coding.key=q.id+":"+lang;
  e.value=coding.drafts.get(coding.key)??q.problem_details?.starter_templates?.[lang]??"";
  e.scrollTop=e.scrollLeft=0;
  editorInput();showRunner();
}
function showRunner(){
  const tool=coding.tools?.[techEl("lang-select").value];
  techEl("mode-indicator").className="tech-mode-indicator "+(tool?.available?"mode-exec":"mode-static");
  techEl("mode-label").textContent=tool?.message||"Checking isolated runner…";
  techEl("submit-btn").disabled=!tool?.available||coding.busy||coding.submitted;
  techEl("run-btn").disabled=coding.busy||coding.submitted;
  techEl("run-btn").textContent=tool?.available?"Run Code":"Estimate complexity";
  techEl("lang-select").disabled=techEl("code-editor").readOnly=coding.busy||coding.submitted;
}
async function initChallenge(q){
  coding.submitted=false;coding.busy=false;
  coding.tools=null;
  onTechLangChange();
  for(const id of ["next-btn","finish-btn"])techEl(id).style.display="none";
  techEl("submit-btn").style.display="inline-flex";
  await checkRunner(q);
}
async function checkRunner(q=currentSession.questions[currentQIndex]){
  try{
    const r=await authedFetch("/api/interview/runtimes");
    if(!r.ok)throw Error();
    const data=await r.json();
    if(q.id!==coachState.qid)return;
    coding.tools=data.languages;coding.policy=data.coach;
    document.getElementById("coach-sub").textContent=data.coach==="strict"?"Assessment • coaching disabled":data.coach==="practice"?"Practice • full solutions on explicit request":"Guided • hints and debugging";
    document.getElementById("coach-solution").hidden=data.coach!=="practice";
    if(coachState.open)renderCoachMessages();
    showRunner();
  }catch{if(q.id!==coachState.qid)return;coding.tools=null;showRunner();techEl("mode-label").textContent="Could not verify the runner. Reload to retry.";}
}
function resultText(data,submit){
  const r=data.execution_result;
  let lines=[];
  if(!r)lines.push(data.error||"Execution unavailable.","No code was run. No score recorded.");
  else {
    lines.push(r.status+" · "+r.passed+"/"+r.total+" passed · "+r.failed+" failed · "+r.elapsed_ms+" ms total");
    if(submit)lines.push("Score "+data.score+"/10 · "+(data.assisted?"Coach assisted":"No Coach requests recorded")+" · Includes private tests");
    for(const d of r.details){
      lines.push("","Sample "+d.case+" · "+d.status+" · Build "+d.compile_ms+" ms"+(d.run_ms!=null?" · Run "+d.run_ms+" ms":""),
      "Input: "+JSON.stringify(d.input),"Expected: "+JSON.stringify(d.expected),d.error||"Actual: "+JSON.stringify(d.actual));
    }
  }
  lines.push("","Complexity estimate","Time "+data.time_complexity+" · Auxiliary space "+data.space_complexity,data.explanation,data.improvement_tip);
  return lines.join("\n");
}
async function runChallenge(submit=false){
  if(coding.busy||coding.submitted)return;
  const q=currentSession.questions[currentQIndex],code=techEl("code-editor").value;
  if(!code.trim())return alert("Enter your solution first.");
  if(submit&&!coding.tools?.[techEl("lang-select").value]?.available)return;
  const panel=techEl("dryrun-panel");
  coding.busy=true;showRunner();
  panel.style.display="block";panel.textContent=submit?"Evaluating submission…":"Checking your draft…";
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),125000);
  try{
    const r=await authedFetch("/api/interview/"+(submit?"answer":"analyze-code"),{
      method:"POST",signal:controller.signal,headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question_id:q.id,code_submission:code,code_language:techEl("lang-select").value})});
    const data=await r.json();
    if(q.id!==coachState.qid)return;
    if(r.status===503 || !data.execution_result)await checkRunner(q);
    if(!r.ok)throw Error(data.detail||"Internal Execution Error");
    panel.textContent=resultText(data,submit);
    if(submit){
      coding.submitted=true;
      techEl("submit-btn").style.display="none";
      techEl(currentQIndex+1<currentSession.questions.length?"next-btn":"finish-btn").style.display="inline-flex";
    }
  }catch(e){if(q.id===coachState.qid)panel.textContent="Internal Execution Error · "+e.message+" Retry the same draft.";}
  finally{clearTimeout(timer);if(q.id===coachState.qid){coding.busy=false;showRunner();}}
}
function runTechDryRun(){return runChallenge(false);}
function submitTechCode(){return runChallenge(true);}
