import json,sys,numpy as np,subprocess,mlx_whisper
keeps=json.loads(sys.argv[2])
a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",sys.argv[1],"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True).stdout,np.int16).astype(np.float32)/32768
for i,(s,e) in enumerate(keeps,1):
    r=mlx_whisper.transcribe(a[int(s*16000):int(e*16000)],path_or_hf_repo="mlx-community/whisper-large-v3-turbo",language="en",condition_on_previous_text=False)
    print(f"{i:2d} {s:7.2f}-{e:7.2f} | {r['text'].strip()}")
