import os
import re, os, pocketsphinx
from num2words import num2words
D=os.path.join(os.path.dirname(pocketsphinx.__file__),'model','en-us','cmudict-en-us.dict')
DICT=set(l.split()[0] for l in open(D))
def blocks(path=os.environ.get("S06_VO_TEXT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "vo.txt"))):
    out=[]
    for m in re.finditer(r"=== VO (\d+) · ([0-9:]+) ===\n(.*?)(?=\n=== VO|\Z)", open(path).read(), re.S):
        out.append((int(m.group(1)), m.group(2), m.group(3).strip()))
    return out
def words(t):
    t=t.replace("%"," percent")
    def yr(m):
        n=int(m.group(0))
        if 1100<=n<=1999: return num2words(n,to="year")
        return num2words(n)
    t=re.sub(r"\d+(?:\.\d+)?", lambda m: yr(m) if "." not in m.group(0) else num2words(float(m.group(0))), t)
    t=t.lower().replace("-"," ").replace("’","'")
    w=re.findall(r"[a-z']+",t)
    return [x.strip("'") for x in w if x.strip("'")]
if __name__=="__main__":
    B=blocks(); allw=[w for b in B for w in words(b[2])]
    print(len(B), len(allw))
    print(sorted(set(w for w in allw if w not in DICT)))
