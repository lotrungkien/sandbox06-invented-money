import json, time
from pocketsphinx import Decoder
from norm import blocks, words
B=blocks()
allw=[]; owner=[]
for i,(n,t,txt) in enumerate(B):
    w=words(txt); allw+=w; owner+=[n]*len(w)
d=Decoder(samprate=16000, bestpath=False, beam=1e-80, wbeam=1e-60)
for w,ph in (("chatbots","CH AE T B AA T S"),("cowrie","K AW R IY"),("moss's","M AO S IH Z")):
    d.add_word(w,ph,True)
d.set_align_text(" ".join(allw))
data=open("vo16k.wav","rb").read()[44:]
t=time.time(); d.start_utt(); d.process_raw(data, full_utt=True); d.end_utt()
seg=[(s.word,s.start_frame,s.end_frame) for s in d.seg()]
print("time",time.time()-t, "segs",len(seg))
ws=[s for s in seg if s[0] not in ("<s>","</s>","<sil>","[NOISE]")]
print(len(ws), len(allw))
json.dump({"seg":seg,"words":allw,"owner":owner}, open("align.json","w"))
