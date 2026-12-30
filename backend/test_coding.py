"""Controlled function fixtures, executed via research/technical_tests.py only."""
import sys,os,time,json
assert os.environ.get("DATABASE_URL")=="sqlite:///./test_coding.db"
import trusted_judge,code_executor as j
from question_bank import CODING_PROBLEM_BANK as bank
from coding_harness import unit
if "--guard" in sys.argv:
    from fastapi.testclient import TestClient
    from unittest.mock import patch
    import main,models,ai_engine,coding_analysis
    os.environ.update(IQ_JUDGE="",TRUSTED_LOCAL_CODE_TESTS="1",IQ_COACH_MODE="strict")
    client=TestClient(main.app)
    main.app.dependency_overrides[main.get_current_user]=lambda:models.User(id=1,name="Test User")
    assert client.get("/technical.js").status_code==200
    info=client.get("/api/interview/runtimes").json()
    assert not any(x["available"] for x in info["languages"].values())
    s=client.post("/api/interview/start",json=dict(mode="technical",role="Developer",num_questions=1)).json()
    q=s["questions"][0]
    data=dict(question_id=q["id"],code_submission="def demo(): return 1",code_language="python")
    with patch.object(j,"_container",side_effect=AssertionError):
        assert client.post("/api/interview/answer",json=data).status_code==503
        assert client.post("/api/interview/analyze-code",json=data).json()["execution_result"] is None
        assert client.post("/api/interview/coach",json=dict(**data,message="Hint")).status_code==403
    print("Unconfigured runner and strict policy passed")
    for difficulty,limit in main.coding_limits().items():
        for count in range(1,limit+1):
            settings=dict(mode="technical",difficulty=difficulty,num_questions=count)
            with patch.object(main,"_get_latest_resume",side_effect=AssertionError), patch.object(main.hr_flow,"role_info",side_effect=AssertionError):
                r=client.post("/api/interview/start",json={**settings,"role":"unused","company":"unused","use_resume":True,"resume_id":99999,"review":"invalid"})
            assert r.status_code==200,r.text[:200]
            body=r.json()
            assert body["role"]==body["company"]==""
            assert len({item["text"] for item in body["questions"]})==count
            assert all(item["difficulty"]==difficulty and "exec_spec" not in item["problem_details"] for item in body["questions"])
        assert client.post("/api/interview/start",json={**settings,"num_questions":limit+1}).status_code==422
    for bad in ({"mode":"hr"},{"mode":"hr","role":" "},{"mode":"unknown"},{"mode":"technical","difficulty":"invalid"},{"mode":"technical","num_questions":0}):
        assert client.post("/api/interview/start",json=bad).status_code==422
    assert client.post("/api/interview/start",json={"mode":"hr","role":"Backend Developer","company":"Test"}).status_code==200
    print("All bank counts, settings isolation and AI role validation passed")
    with patch.dict(os.environ,IQ_JUDGE="runsc"),patch.object(j.shutil,"which",return_value=None):
        j._cache=(0,{})
        assert all("Docker CLI" in x["message"] for x in j.capabilities().values())
    assert j.match([1,0],[0,1],{"function_name":"twoSum"})
    assert not j.match(True,1,{})
    for fail in [TimeoutError(),ValueError("invalid response"),RuntimeError("HTTP 429")]:
        with patch.object(ai_engine,"ai_available",return_value=True),patch.object(ai_engine,"_call_llm",side_effect=fail) as call:
            answer=ai_engine.coach_reply(bank[0],"Hint",code="api_key=secret-canary",language="python")
            assert answer["source"]=="rules" and "secret-canary" not in call.call_args.args[0]
    print("Missing CLI, comparison, redaction and provider failure checks passed")
    for draft,expected in [("def f(n): return 2","O(1)"),("def f(n):\n while n: n//=2","O(log n)"),
            ("def f(a):\n for i in a: print(i)","O(n)"),("def f(a): return sorted(a)","O(n log n)"),
            ("def f(a):\n for i in a:\n  for j in a: print(i,j)","O(n²)"),
            ("def f(a):\n for i in a:\n  for j in a:\n   for k in a: print(k)","O(n³)"),
            ("def f(n): return n if n<2 else f(n-1)+f(n-2)","O(2^n)"),
            ("def permute(n):\n for i in range(n):\n  swap(i,n);permute(n-1)","O(n!)"),
            ("not valid python ?","Uncertain")]:
        got=coding_analysis.estimate(draft,"python")["time_complexity"]
        assert got==expected,(draft,got)
    print("9 complexity patterns passed")
    for language,draft in bank[5]["starter_templates"].items():
        os.environ["IQ_COACH_MODE"]="practice"
        with patch.object(ai_engine,"ai_available",return_value=True),patch.object(ai_engine,"_call_llm",return_value=chr(96)*3+language+"\n"+draft+"\n"+chr(96)*3) as llm:
            answer=ai_engine.coach_reply(bank[5],"Give me the complete solution",language=language,practice=True)
            assert answer["level"]==5 and answer["source"]=="ai",answer
            assert "exec_spec" not in llm.call_args.args[0]
            a=ai_engine.coach_reply(bank[5],"Give me a hint",language=language,practice=True)
            assert chr(96)*3 not in a["reply"]
    print("Practice signatures, hint restrictions and prompt boundaries passed")
    sys.exit()
isolated="--isolated" in sys.argv
if isolated:
    info=j.capabilities()
    for lang,tool in info.items():
        print(lang,tool["message"])
    if not all(t["available"] for t in info.values()):
        sys.exit("The four-language sandbox is not ready. No programs executed.")
else:
    trusted_judge.enable()
p=bank[5]
spec=p["exec_spec"]
good={
"python":"""def lengthOfLongestSubstring(s):
    last={}
    left=best=0
    for right,ch in enumerate(s):
        left=max(left,last.get(ch,-1)+1)
        last[ch]=right
        best=max(best,right-left+1)
    return best""",
"javascript":"""function lengthOfLongestSubstring(s){
const last=new Map(); let left=0,best=0;
for(let i=0;i<s.length;i++){
 if(last.has(s[i]))left=Math.max(left,last.get(s[i])+1);
 last.set(s[i],i);best=Math.max(best,i-left+1);
}return best;}""",
"java":"""class Solution{public int lengthOfLongestSubstring(String s){
Map<Character,Integer> last=new HashMap<>();int left=0,best=0;
for(int i=0;i<s.length();i++){char c=s.charAt(i);
left=Math.max(left,last.getOrDefault(c,-1)+1);
last.put(c,i);best=Math.max(best,i-left+1);}
return best;}}""",
"cpp":"""class Solution{public:int lengthOfLongestSubstring(string s){
unordered_map<char,int> last;int left=0,best=0;
for(int i=0;i<(int)s.size();i++){left=max(left,last[s[i]]);
last[s[i]]=i+1;best=max(best,i-left+1);}return best;}};"""
}
for lang,solution in good.items():
    if not isolated and not j.host_tools()[lang]:print(lang,"unavailable");continue
    if "--api" in sys.argv:
        from fastapi.testclient import TestClient
        import main,models
        from database import SessionLocal
        c=TestClient(main.app)
        main.app.dependency_overrides[main.get_current_user]=lambda:models.User(id=1,name="Test User")
        s=c.post("/api/interview/start",json=dict(mode="technical",difficulty="medium",num_questions=1)).json()
        assert s["questions"][0]["problem_details"]["title"]==p["title"]
        assert "exec_spec" not in s["questions"][0]["problem_details"]
        q=s["questions"][0]["id"]
        data=dict(question_id=q,code_language=lang,code_submission=solution)
        def post(route,**extra):
            r=c.post("/api/interview/"+route,json={**data,**extra})
            assert r.is_success,(r.status_code,r.text[:250])
            return r.json()
        a=post("analyze-code")["execution_result"]
        assert a["passed"]==a["total"]==3
        h=post("coach",message="Give me a hint")
        assert h["source"]=="rules" and "window" in h["reply"].lower(),h
        b=post("answer")
        assert b["score"]==10 and b["execution_result"]["total"]==7 and b["assisted"]
        assert len(b["execution_result"]["details"])==3 and "dvdf" not in json.dumps(b)
        assert b==post("answer")
        with SessionLocal() as db:
            assert db.query(models.Answer).filter_by(question_id=q).count()==1
        session_id=s["id"]
        complete=c.post(f"/api/interview/{session_id}/complete")
        assert complete.is_success and complete.json()["overall_score"]==10,complete.text[:180]
        assert c.post(f"/api/interview/{session_id}/complete").is_success
        with SessionLocal() as db:
            assert db.query(models.InterviewSession).filter_by(id=session_id,status="completed").count()==1
        recent=c.get("/api/dashboard").json()["recent_sessions"]
        assert any(row["id"]==session_id and row["score"]==10 for row in recent)
        assert c.get(f"/api/interview/{session_id}/roadmap-pdf").content.startswith(b"%PDF")
        print(lang,"API",a["elapsed_ms"],b["execution_result"]["elapsed_ms"],h["reply"][:80])
        continue
    if "--structures" in sys.argv:
        for index,programs in [
            (4, dict(python="def reverseList(head):\n p=None\n while head: head.next,p,head=p,head,head.next\n return p",
                javascript="function reverseList(h){let p=null;while(h){const n=h.next;h.next=p;p=h;h=n;}return p;}",
                java="class Solution{public ListNode reverseList(ListNode h){ListNode p=null;while(h!=null){ListNode n=h.next;h.next=p;p=h;h=n;}return p;}}",
                cpp="class Solution{public:ListNode* reverseList(ListNode*h){ListNode*p=nullptr;while(h){auto n=h->next;h->next=p;p=h;h=n;}return p;}};")),
            (9,dict(python="""def numIslands(g):
 def visit(i,j):
  if i<0 or j<0 or i>=len(g) or j>=len(g[0]) or g[i][j]=='0':return 0
  g[i][j]='0'
  visit(i-1,j);visit(i+1,j);visit(i,j-1);visit(i,j+1)
  return 1
 return sum(visit(i,j) for i in range(len(g)) for j in range(len(g[0])))""",
                javascript="""function numIslands(g){
function f(i,j){if(g[i]?.[j]!=='1')return 0;g[i][j]='0';f(i+1,j);f(i-1,j);f(i,j+1);f(i,j-1);return 1}
let n=0;for(let i=0;i<g.length;i++)for(let j=0;j<g[i].length;j++)n+=f(i,j);return n;}""",
                java="""class Solution{int f(char[][]g,int i,int j){if(i<0||j<0||i>=g.length||j>=g[0].length||g[i][j]=='0')return 0;
g[i][j]='0';f(g,i-1,j);f(g,i+1,j);f(g,i,j-1);f(g,i,j+1);return 1;}
public int numIslands(char[][]g){int n=0;for(int i=0;i<g.length;i++)for(int j=0;j<g[i].length;j++)n+=f(g,i,j);return n;}}""",
                cpp="""class Solution{int f(vector<vector<char>>&g,int i,int j){if(i<0||j<0||i>=g.size()||j>=g[0].size()||g[i][j]=='0')return 0;
g[i][j]='0';f(g,i-1,j);f(g,i+1,j);f(g,i,j-1);f(g,i,j+1);return 1;}
public:int numIslands(vector<vector<char>>&g){int n=0;for(int i=0;i<g.size();i++)for(int j=0;j<g[i].size();j++)n+=f(g,i,j);return n;}};"""))]:
            run=j.run_test_cases(programs[lang],bank[index]["exec_spec"],lang,True)
            print(lang,bank[index]["title"],run["status"],run["passed"])
            assert run["all_passed"],run
        continue
    result=j.run_test_cases(solution,spec,lang,True)
    print(lang,result["status"],result["passed"],result.get("elapsed_ms"),result["details"][0]["error"])
    assert result["passed"]==7
    for mode,body in [("Wrong Answer","return 0"),("Compilation Error","return #!!???"),
                      ("Runtime Error",dict(python="raise ValueError()",javascript="throw Error()",java="throw new RuntimeException()",cpp="throw 1")[lang]),
                      ("Time Limit Exceeded","while True: pass" if lang=="python" else "while(true){}")]:
        if mode=="Compilation Error":body="if ("
        code=solution.replace("return best",body)
        if mode=="Time Limit Exceeded" and lang=="java":code=code.replace("while(true){};","while(true){}")
        r=j.run_test_cases(code,{**spec,"tests":spec["tests"][:1]},lang)
        print(lang,r["status"])
        assert r["status"]==mode
    if isolated and lang=="java":
        # Request more than the 256 MiB JVM heap without filling host memory.
        code=solution.replace("return best", "return new byte[300000000].length")
        r=j.run_test_cases(code,{**spec,"tests":spec["tests"][:1]},lang)
        assert r["status"]=="Memory Limit Exceeded",r
        print("Java heap limit passed")
    for entry in bank:
        sp=entry["exec_spec"]
        test=(sp.get("tests") or sp["op_tests"])[0]
        res=j._container(lang,unit(entry["starter_templates"][lang],lang,sp,test))
        assert res["status"]=="ok",(entry["id"],lang,res)
    print(lang,"all 12 starters executed")
