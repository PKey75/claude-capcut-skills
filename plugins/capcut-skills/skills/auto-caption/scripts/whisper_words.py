#!/usr/bin/env python3
"""Word timings for the cut timeline: transcribe each kept piece of the source clip and map the words onto the timeline.
usage: whisper_words.py <job.json> <out.json>   (job = {"job": [{path, a, b, t0}], "fixes": ["wrong=right", ...]})

Run by ppc.py with the Python environment of the reel-cut skill. It uses the same speech model reel-cut downloads
(mlx-community/whisper-large-v3-turbo), so nothing is downloaded a second time. English speech."""
import json, re, subprocess, sys
import numpy as np
import mlx_whisper

MODEL = "mlx-community/whisper-large-v3-turbo"

job = json.load(open(sys.argv[1]))
fixes = [f.split("=", 1) for f in job.get("fixes", [])]
cache = {}
words = []
for j in job["job"]:
    if j["path"] not in cache:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", j["path"], "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True)
        if raw.returncode or not raw.stdout:
            sys.exit("could not read the sound of " + j["path"] + ": " + raw.stderr.decode(errors="ignore").strip())
        cache[j["path"]] = np.frombuffer(raw.stdout, np.int16).astype(np.float32) / 32768
    a = cache[j["path"]]
    seg = a[int(j["a"] * 16000):int(j["b"] * 16000)]
    if len(seg) < 1600:                                                   # under 0.1 s: nothing to hear
        continue
    r = mlx_whisper.transcribe(seg, path_or_hf_repo=MODEL, word_timestamps=True, language="en",
                               condition_on_previous_text=False)
    for g in r["segments"]:
        for x in g.get("words", []):
            t = x["word"].strip()
            for old, new in fixes:
                t = re.sub(rf"(?i)\b{re.escape(old)}\b", new, t)
            if not t:
                continue
            if words and re.fullmatch(r"\.\d+", t) and re.fullmatch(r"\d+", words[-1]["text"]):   # "5 .2" -> "5.2"
                words[-1]["text"] += t; words[-1]["end"] = round(j["t0"] + x["end"], 3); continue
            words.append({"text": t, "start": round(j["t0"] + x["start"], 3), "end": round(j["t0"] + x["end"], 3)})
json.dump(words, open(sys.argv[2], "w"), ensure_ascii=False)
