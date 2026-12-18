#!/usr/bin/env python3
"""Caption plan from the CUT: word timings per kept piece (accurate), mapped to the edited timeline, chunked
short (2-3 words, never across a pause/sentence end), each chunk assigned a preset by its on-screen time.
usage: ~/.capcut-skills/venv/bin/python caption_plan.py <media> keeps.json [--jcut-overlaps "1,2,..."] [--anim 0.40] [--hold 0.20] > plan.json
"""
import argparse, json, subprocess, sys
import numpy as np, mlx_whisper

ap = argparse.ArgumentParser()
ap.add_argument("media"); ap.add_argument("keeps")
ap.add_argument("--jcut-overlaps", default=""); ap.add_argument("--fps", type=float, default=30)
ap.add_argument("--anim", type=float, default=0.40, help="preset A entrance length (s)")
ap.add_argument("--hold", type=float, default=0.20, help="min readable hold after the entrance (s)")
a = ap.parse_args()
keeps = [k[:2] for k in json.load(open(a.keeps))]
ovl = [int(x) for x in a.jcut_overlaps.split(",") if x] or [0] * len(keeps)
audio = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", a.media, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                                     capture_output=True).stdout, np.int16).astype(np.float32) / 32768
words, pos = [], 0.0
for i, (s, e) in enumerate(keeps):
    r = mlx_whisper.transcribe(audio[int(s * 16000):int(e * 16000)], path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
                               language="en", word_timestamps=True, condition_on_previous_text=False)
    for sg in r["segments"]:
        for w in sg.get("words", []):
            t0, t1 = pos + max(0, w["start"]), pos + min(e - s, w["end"])
            if t1 > t0: words.append({"w": w["word"].strip(), "s": round(t0, 3), "e": round(t1, 3), "piece": i})
    pos += (e - s) - (ovl[i] / a.fps if i < len(ovl) else 0)
WEAK = set("a an the and or but so to of in on at for with is are was it its i you we this that my your me be do if as by".split())
chunks, cur = [], []
for k, w in enumerate(words):
    cur.append(w)
    nxt = words[k + 1] if k + 1 < len(words) else None
    gap = (nxt["s"] - w["e"]) if nxt else 9
    end_sent = w["w"][-1:] in ".?!,"
    if len(cur) >= 3 or gap > 0.13 or end_sent or (len(cur) == 2 and nxt and nxt["w"].lower().strip(".,") in WEAK):
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
out = []
for c in chunks:
    s, e = c[0]["s"] - 2 / a.fps, c[-1]["e"]        # land 2 frames early
    out.append({"text": " ".join(w["w"] for w in c), "s": round(s, 3), "e": round(e, 3)})
for k in range(len(out) - 1):                      # each caption stays until the next starts
    out[k]["e"] = round(max(out[k]["e"], min(out[k + 1]["s"], out[k]["e"] + 0.5)), 3)
need = a.anim + a.hold
for c in out:
    d = c["e"] - c["s"]
    c["preset"] = "A" if d >= need else "B"
json.dump(out, sys.stdout, indent=0)
d = np.array([c["e"] - c["s"] for c in out])
print(f"\n# {len(out)} captions, median {np.median(d):.2f}s, A {sum(c['preset']=='A' for c in out)} / B {sum(c['preset']=='B' for c in out)} (need {need:.2f}s for A)", file=sys.stderr)
