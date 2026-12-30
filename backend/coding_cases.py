"""Server-only boundary checks. Never attach these to a Question or an AI prompt."""
def extra(spec):
    name=spec.get("function_name")
    if spec.get("kind")=="class_ops":
        return [dict(ops=["LRUCache","put","put","get","put","get","get"],
                     args=[[1],[1,2],[1,3],[1],[2,7],[1],[2]],expected=[None,None,None,3,None,-1,7]),
                dict(ops=["LRUCache","get","put","get"],args=[[2],[0],[0,0],[0]],expected=[None,-1,None,0])]
    data={
        "twoSum":[([[3,3],6],[0,1]),([[-5,6,0,9],4],[0,3])],
        "maxProfit":[([[4]],0),([[2,4,1,7]],6)],
        "isPalindrome":[([" "],True),(["0P"],False)],
        "isValid":[(["("],False),(["([)]"],False),(["{[()]}"],True)],
        "reverseList":[([[]],[]),([[-1]],[-1])],
        "lengthOfLongestSubstring":[([""],0),(["abba"],2),(["dvdf"],3),(["abcde"*10000],5)],
        "maxArea":[([[0,0]],0),([[4,3,2,1,4]],16)],
        "threeSum":[([[0,0,0,0]],[[0,0,0]]),([[1,2,3]],[])],
        "coinChange":[([[2],0],0),([[1,3,4],6],2)],
        "numIslands":[([[["0"]]],0),([[["0","1"],["1","0"]]],2)],
        "mergeKLists":[([[]],[]),([[[],[-3,2],[-1,2]]],[-3,-1,2,2])]
    }
    return [dict(args=a,expected=e) for a,e in data[name]]
