import json
from norm import blocks
A=json.load(open("align.json")); seg=A["seg"]; owner=A["owner"]
ws=[s for s in seg if s[0] not in ("<s>","</s>","<sil>","[NOISE]")]
B=blocks(); res=[]
for n,t,txt in B:
    idx=[i for i,o in enumerate(owner) if o==n]
    st=ws[idx[0]][1]/100; en=(ws[idx[-1]][2]+1)/100
    res.append({"n":n,"start":st,"end":en,"text":txt,"words":[(ws[i][0],ws[i][1]/100,(ws[i][2]+1)/100) for i in idx]})
json.dump(res,open("blocks.json","w"),indent=0)
for r in res: print(r["n"], "%.2f-%.2f"%(r["start"],r["end"]), r["text"][:50])
