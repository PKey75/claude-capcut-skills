import json,sys,numpy as np,mlx_whisper,subprocess
lo,hi=float(sys.argv[2]),float(sys.argv[3])
a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-ss",str(lo),"-to",str(hi),"-i",sys.argv[1],"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True).stdout,np.int16).astype(np.float32)/32768
r=mlx_whisper.transcribe(a,path_or_hf_repo="mlx-community/whisper-large-v3-turbo",language="en",word_timestamps=True,condition_on_previous_text=False)
ws=[[round(lo+w["start"],2),round(lo+w["end"],2),w["word"].strip()] for s in r["segments"] for w in s.get("words",[])]
json.dump(ws,open(sys.argv[4],'w'))
for s in r['segments']: print(f"{lo+s['start']:7.2f}-{lo+s['end']:7.2f} {s['text'].strip()}")
