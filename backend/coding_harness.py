"""Generate a fresh source unit per case. Only server-owned metadata supplies identifiers."""
import json


PY_LIST = """
class ListNode:
    def __init__(self,val=0,next=None):
        self.val,self.next=val,next
def iqList(a):
    h=None
    for v in reversed(a): h=ListNode(v,h)
    return h
def iqArray(h):
    a=[]
    while h is not None:
        if len(a)>=10000: raise ValueError('cycle or excessive length')
        a.append(h.val)
        h=h.next
    return a
"""
JS_LIST = """
class ListNode {constructor(val=0,next=null){this.val=val;this.next=next;}}
function iqList(a){return a.reduceRight((h,x)=>new ListNode(x,h),null)}
function iqArray(h){let a=[];while(h!==null){if(a.length>=10000)throw Error("cycle or excessive length");a.push(h.val);h=h.next;}return a}
"""
JAVA_LIST = """
class ListNode {
 int val; ListNode next;
 ListNode(){} ListNode(int v){val=v;} ListNode(int v,ListNode n){val=v;next=n;}
 static ListNode iqList(int[] a){ListNode h=null;for(int i=a.length-1;i>=0;i--)h=new ListNode(a[i],h);return h;}
 static List<Integer> iqArray(ListNode h){List<Integer>a=new ArrayList<>();while(h!=null){if(a.size()>=10000)throw new IllegalStateException("cycle or excessive length");a.add(h.val);h=h.next;}return a;}
}
"""
CPP_LIST = """
struct ListNode{int val;ListNode* next; ListNode(int v=0,ListNode* n=nullptr):val(v),next(n){}};
ListNode* iqList(vector<int> a){ListNode* h=nullptr;for(auto i=a.rbegin();i!=a.rend();++i)h=new ListNode(*i,h);return h;}
vector<int> iqArray(ListNode* h){vector<int>a;while(h){if(a.size()>=10000)throw runtime_error("cycle or excessive length");a.push_back(h->val);h=h->next;}return a;}
"""
CPP = """#include <algorithm>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <string>
#include <vector>
#include <queue>
#include <stack>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>
#include <list>
#include <functional>
#include <numeric>
#include <limits>
#include <stdexcept>
#include <cctype>
#include <cmath>
#include <climits>
using namespace std;
template<class T>void iqPrint(const T& x){cout<<boolalpha<<setprecision(17)<<x;}
void iqPrint(const string& x){cout<<quoted(x);}
template<class T>void iqPrint(const vector<T>& a){cout<<"[";bool first=true;for(auto& x:a){if(!first)cout<<",";iqPrint(x);first=false;}cout<<"]";}
"""

def literal(x,lang):
    if lang=="python":return repr(x)
    if lang=="javascript":return json.dumps(x)
    if isinstance(x,list):
        return "{"+",".join(literal(i,lang) for i in x)+"}"
    return json.dumps(x)

def unit(code,lang,spec,case):
    py,js,java=lang=="python",lang=="javascript",lang=="java"
    kind=spec["kind"]
    linked=kind in ("linked_list","merge_k_linked_lists")
    name=spec.get("function_name")
    prefix={"python":"from typing import *\n","javascript":"","java":"import java.util.*;\n","cpp":CPP}[lang]
    helper={"python":PY_LIST,"javascript":JS_LIST,"java":JAVA_LIST,"cpp":CPP_LIST}[lang] if linked else ""
    body=[]
    if kind=="class_ops":
        cap=case["args"][0][0]
        init="iqCache=LRUCache" if py else "const iqCache=new LRUCache" if js else "LRUCache iqCache=new LRUCache" if java else "LRUCache iqCache"
        body.append(f"{init}({cap});")
        body.append("iqOut=[None]" if py else "const iqOut=[null];" if js else "List<Integer> iqOut=new ArrayList<>();iqOut.add(null);" if java else 'ostringstream iqOut;iqOut<<"[null";')
        for op,vals in list(zip(case["ops"],case["args"]))[1:]:
            call="iqCache."+op+"("+",".join(map(str,vals))+")"
            if op=="put":body.append(call+";")
            v=call if op=="get" else "None" if py else "null" if js or java else '"null"'
            body.append(f"iqOut.append({v})" if py else f"iqOut.push({v});" if js else f"iqOut.add({v});" if java else f'iqOut<<","<<{v};')
        result="iqOut" if py or js or java else 'iqOut.str()+"]"'
    else:
        args=[]
        for i,x in enumerate(case["args"]):
            v=literal(x,lang)
            if linked:
                def node(a):
                    return ("ListNode.iqList(new int[]" if java else "iqList(")+literal(a,lang)+")"
                if kind=="linked_list":v=node(x)
                else:
                    items=",".join(node(a) for a in x)
                    v="["+items+"]" if py or js else ("new ListNode[]" if java else "vector<ListNode*>")+"{"+items+"}"
            elif not (py or js) and isinstance(x,list):
                if name=="numIslands":
                    v=("new char[][]" if java else "vector<vector<char>>")+v.replace('"',"'")
                else:v=("new int[]" if java else "vector<int>")+v
            if not (py or js or java):
                body.append(f"auto iqArg{i}={v};")
                v=f"iqArg{i}"
            args.append(v)
        result=("" if py or js else "new Solution()." if java else "Solution().")+name+"("+",".join(args)+")"
        if linked:result=("ListNode." if java else "")+"iqArray("+result+")"
    if py:
        return prefix+helper+code+"\n"+"\n".join(body)+f"\nimport json as _iqjson\n_iqval={result}\nprint('\\nIQ_RESULT:'+_iqjson.dumps(_iqval,allow_nan=False))\n"
    if js:
        return helper+code+"\n;(()=>{\n"+"\n".join(body)+f'\nconst value={result}; console.log("\\nIQ_RESULT:"+JSON.stringify(value===undefined?null:value));'+"})();\n"
    if java:
        if name=="twoSum":result="Arrays.toString("+result+")"
        return prefix+code+"\n"+helper+"\nclass IQMain {public static void main(String[] args) throws Exception{\n"+"\n".join(body)+f'\nvar iqValue={result};System.out.println("\\nIQ_RESULT:"+iqValue);'+"}}\n"
    emit="cout<<iqValue;" if kind=="class_ops" else "iqPrint(iqValue);"
    return prefix+helper+code+"\nint main(){\n"+"\n".join(body)+f'\nauto iqValue={result};cout<<"\\nIQ_RESULT:";{emit}'+"}\n"
