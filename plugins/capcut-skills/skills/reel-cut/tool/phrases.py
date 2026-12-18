"""Speech map from the waveform + one transcription per phrase (accurate cut points).
usage: ~/.capcut-skills/venv/bin/python phrases.py <wav16k> <out.json> [phrase_gap_s=0.3]"""
import json,sys,wave,numpy as np,mlx_whisper
w=wave.open(sys.argv[1]);sr=w.getframerate();a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
gap=float(sys.argv[3]) if len(sys.argv)>3 else 0.3
hop=int(sr*0.01);n=len(a)//hop
db=20*np.log10(np.sqrt(np.mean(a[:n*hop].reshape(n,hop)**2,axis=1)+1e-12))
floor,peak=np.percentile(db,10),np.percentile(db,95);thr=floor+0.35*(peak-floor)
sp=db>thr
runs=[];i=0
while i<n:
    if sp[i]:
        j=i
        while j<n and sp[j]: j+=1
        runs.append([i/100,j/100]);i=j
    else: i+=1
runs=[r for r in runs if r[1]-r[0]>=0.06]
ph=[]
for r in runs:
    if ph and r[0]-ph[-1][1]<gap: ph[-1][1]=r[1]
    else: ph.append(list(r))
out=[]
for s,e in ph:
    seg=a[int(max(0,s-0.05)*sr):int((e+0.05)*sr)]
    t=mlx_whisper.transcribe(seg,path_or_hf_repo="mlx-community/whisper-large-v3-turbo",language="en",condition_on_previous_text=False)["text"].strip() if e-s>0.25 else ""
    out.append({"s":round(s,2),"e":round(e,2),"text":t})
json.dump({"floor":float(floor),"peak":float(peak),"thr":float(thr),"speech_runs":runs,"phrases":out},open(sys.argv[2],"w"))
for k,p in enumerate(out,1): print(f"{k:3d} {p['s']:7.2f}-{p['e']:7.2f} | {p['text']}")
