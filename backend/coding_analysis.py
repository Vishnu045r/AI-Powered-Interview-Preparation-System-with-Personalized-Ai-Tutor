"""Conservative syntax estimates for common patterns, never used for correctness."""
import ast,re
def estimate(code,lang,optimal=None):
    depth=0
    calls=0
    if lang=="python":
        try:
            tree=ast.parse(code)
            def visit(n,level=0,fn=""):
                nonlocal depth,calls
                if isinstance(n,ast.FunctionDef):fn=n.name
                if isinstance(n,(ast.For,ast.While)):level+=1
                if isinstance(n,ast.comprehension):level+=1
                if isinstance(n,ast.Call) and getattr(n.func,"id",None)==fn:calls+=1
                depth=max(depth,level)
                for c in ast.iter_child_nodes(n):visit(c,level,fn)
            visit(tree)
            code=ast.unparse(tree)
        except (SyntaxError,RecursionError):code=""
    else:
        code=re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"',"",code,flags=re.S)
        stack=[]
        pending=0
        for token in re.findall(r"\b(?:for|while)\b|[{}]|;",re.sub(r"for\s*\([^)]*\)","for",code)):
            if token in ("for","while"):
                pending+=1
                depth=max(depth,sum(stack)+pending)
            elif token=="{":stack.append(pending);pending=0
            elif token=="}" and stack:stack.pop()
            elif token==";":pending=0
        for name in re.findall(r"\b(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?\{",code):
            if name not in ("for","while","if","switch","catch"):
                calls=max(calls,len(re.findall(r"\b"+re.escape(name)+r"\s*\(",code))-1)
    has=lambda p:bool(re.search(p,code))
    sort=has(r"\b(?:sort|sorted)\s*\(")
    storage=has(r"\b(?:dict|set|Map|Set|HashMap|HashSet|unordered_map|unordered_set|ArrayList|append|push_back|push|deque|Counter)\b|=\s*(?:\{\}|\[\]|new \w+\[\w+\])")
    shrink=has(r">>=|[/]{1,2}=\s*2|\b\w+\s*\*=\s*2|(?:low|left|lo)\s*=\s*mid\s*\+")
    window=depth==2 and has(r"\b(?:left|start|low)(?:\s*\+=\s*1|\+\+)") and has(r"\bwhile\b") and not has(r"\b(?:left|start|low)\s*=\s*(?:right|i)\b")
    t=s="Uncertain"
    reasons=[f"Loop depth {depth}, possible recursive call sites {calls}."]
    if sort:reasons.append("Comparison sort assumed.")
    if storage:reasons.append("Growing collection detected. Hash operations assume average constant time.")
    if calls:
        if calls==1 and not depth:
            if shrink or has(r"/+\s*2"):t=s="O(log n)"
            elif has(r"-\s*1"):t=s="O(n)"
        if calls==2 and not depth and has(r"-\s*1"):t,s="O(2^n)","O(n)"
        if depth and has(r"permut") and has(r"used|visited|swap"):t,s="O(n!)","O(n)"
        reasons.append("Growth depends on branching, memoization and work per call. Check the recurrence.")
        if has(r"cache|memo"):t=s="Uncertain"
    elif code.strip() and not has(r"\bpass\b|while\s*(?:True|\(true\))"):
        if window:
            t="Uncertain"
            reasons.append("If both pointers only advance, total pointer moves may be linear.")
        elif depth and shrink:t="O(log n)" if depth==1 else "O(n log n)" if depth==2 else t
        elif sort:t="O(n log n)" if depth<=1 else t
        elif depth:t={1:"O(n)",2:"O(n²)",3:"O(n³)"}.get(depth,t)
        elif has(r"\breturn\s+(?:\w+|\d+)\s*[;\n}]?\s*}*\s*$"):t="O(1)"
        if depth and not sort:s="O(n)" if storage else "O(1)"
        elif t=="O(1)" and not storage:s="O(1)"
        if has(r"\bgrid\b") and depth>=2:t=s="Uncertain";reasons.append("Track rows and columns independently.")
        if has(r"\b(?:indexOf|includes|substring|slice|substr|insert|erase|find)\s*\(") and depth:
            t="Uncertain";reasons.append("Check the cost of search, copying or shifting inside loops.")
    reasons.append("Assumes linear loop bounds unless halving is detected. Excludes returned output.")
    if has(r"\b(?:sum|max|min|len|sorted)\(") and depth==0 and not sort and not calls and has(r"\b(?:sum|max|min)\("):
        t=s="Uncertain"
    if optimal:reasons.append(f"Problem reference: time {optimal.get('time')}, space {optimal.get('space')}.")
    tip="Check repeated scans and whether one lookup can replace an inner loop." if depth>1 else "Check whether auxiliary storage grows with input size."
    return dict(time_complexity=t,space_complexity=s,explanation=" ".join(reasons),improvement_tip=tip)
