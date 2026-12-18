#!/usr/bin/env python3
"""Safe self-check after install. It never opens, clicks or controls CapCut and reads nothing inside a project.
It checks the Mac, the tools and the settings, then runs the cut maths on a made-up sound and a made-up timeline.

usage: ~/.capcut-skills/venv/bin/python selfcheck.py
"""
import copy, json, os, platform, shutil, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
bad = []


def line(ok, what, fix=""):
    print(("OK       " if ok else "MISSING  ") + what + ("" if ok or not fix else "\n         -> " + fix))
    if not ok: bad.append(what)


# 1. the Mac
line(platform.system() == "Darwin", "macOS", "this tool only runs on a Mac")
line(platform.machine() == "arm64", "Apple Silicon (M1 or newer)", "the transcription (mlx-whisper) does not run on Intel Macs")

# 2. tools
line(shutil.which("ffmpeg") is not None, "ffmpeg", "install it, for example: brew install ffmpeg")
import config as _C0
for h in ("click", "curtain", "ocr", "ocrfind", "ocrboxes"):
    line(os.access(_C0.tool(h), os.X_OK), "helper " + h + " (" + _C0.tool(h) + ")",
         "in this tool folder: mkdir -p ~/.capcut-skills/bin && for f in click curtain ocr ocrfind ocrboxes; do swiftc -O $f.swift -o ~/.capcut-skills/bin/$f; done")

# 3. Python packages
try:
    import numpy as np
    line(True, "numpy in this Python")
except Exception:
    np = None
    line(False, "numpy in this Python", "run this file with ~/.capcut-skills/venv/bin/python, or: ~/.capcut-skills/venv/bin/pip install numpy")

# 4. settings
try:
    import config as CFG
    line(True, "config.json readable")
except Exception as e:
    CFG = None
    line(False, "config.json readable", str(e))
if CFG:
    py = CFG.WHISPER_PYTHON
    line(os.path.exists(py), "whisper_python exists (" + py + ")", "create it: python3 -m venv ~/.capcut-skills/venv && ~/.capcut-skills/venv/bin/pip install --upgrade pip && ~/.capcut-skills/venv/bin/pip install mlx-whisper --no-deps && ~/.capcut-skills/venv/bin/pip install mlx numba numpy scipy tiktoken huggingface_hub more-itertools tqdm")
    if os.path.exists(py):
        r = subprocess.run([py, "-c", "import mlx_whisper, numpy"], capture_output=True, text=True)
        line(r.returncode == 0, "mlx-whisper and numpy import in whisper_python", "~/.capcut-skills/venv/bin/pip install mlx-whisper numpy")
    root = CFG.CAPCUT_PROJECTS
    ok = os.path.isdir(root)
    line(ok, "capcut_projects folder exists (" + root + ")",
         "open CapCut once and make a project; if your projects are somewhere else, put that folder in ~/.capcut-skills/config.json as capcut_projects")
    if ok:
        print("         " + str(sum(os.path.isdir(os.path.join(root, d)) for d in os.listdir(root))) + " project folders found (not opened)")
    try:
        ok = len(CFG.TIMECODE_REGION.split(",")) == 4 and all(int(x) >= 0 for x in CFG.TIMECODE_REGION.split(","))
    except Exception:
        ok = False
    line(ok, "timecode_region has the form x,y,w,h", 'for example "1780,1395,260,30"')

# 5. the J-cut template
tpl = os.path.join(HERE, "templates", "jcut_audio_template.json")
try:
    t = json.load(open(tpl, encoding="utf-8"))
    ok = t["tracks"][0]["segments"][0]["material_id"] == t["materials"]["audios"][0]["id"]
except Exception:
    ok = False
line(ok, "templates/jcut_audio_template.json", "copy the file again from the download")

# 6. the cut maths on a made-up sound (three bursts of sound with silence between) and a made-up timeline
if np is not None and CFG and ok:
    try:
        import capcut_live as CL, jcuts as J, trim as T
        sr = 16000
        rng = np.random.default_rng(1)
        a = rng.normal(0, 0.0005, sr * 6)
        bursts = [(0.5, 1.5), (2.0, 2.8), (4.0, 5.0)]
        for s, e in bursts:
            n = int((e - s) * sr)
            a[int(s * sr):int(s * sr) + n] += 0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / sr)
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "test.wav")
            w = wave.open(wav, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
            keeps = T.refine(wav, [[s - 0.1, e + 0.1] for s, e in bursts])
            ovl = J.overlaps(wav, keeps)
        edges_ok = len(keeps) == 3 and all(abs(k[0] - b[0]) < 0.15 and abs(k[1] - b[1]) < 0.4 for k, b in zip(keeps, bursts))
        line(edges_ok, "trim: 3 sounds in, 3 pieces out at the right places " + str(keeps))
        line(len(ovl) == 2 and all(1 <= x <= 4 for x in ovl), "J-cut overlaps between 1 and 4 frames " + str(ovl))
        seg = {"id": "S", "material_id": "M", "extra_material_refs": [],
               "source_timerange": {"start": 0, "duration": 6 * CL.US}, "target_timerange": {"start": 0, "duration": 6 * CL.US}}
        draft = {"duration": 6 * CL.US, "tracks": [{"type": "video", "segments": [seg]}],
                 "materials": {"videos": [{"id": "M", "path": "/made/up/clip.mp4", "duration": 6 * CL.US}]}}
        d1 = copy.deepcopy(draft); tot = CL.apply_keeps(d1, keeps)
        line(len(d1["tracks"][0]["segments"]) == 3 and abs(tot / CL.US - sum(e - s for s, e in keeps)) < 0.001,
             "plain cut on a made-up timeline: 3 pieces, %.2f s" % (tot / CL.US))
        d2 = copy.deepcopy(draft); tot2 = J.apply_jcuts(d2, keeps, ovl)
        kinds = [t["type"] for t in d2["tracks"]]
        line(kinds == ["video", "audio", "audio"] and len(d2["tracks"][0]["segments"]) == 3 and tot2 < tot,
             "J-cuts on a made-up timeline: 1 picture track + 2 sound tracks, %.2f s" % (tot2 / CL.US))
        json.loads(json.dumps(d2, ensure_ascii=False, separators=(",", ":")))
    except Exception as e:
        line(False, "the cut maths", repr(e))

print()
if bad:
    print(str(len(bad)) + " thing(s) to fix, see the lines marked MISSING. CapCut was not touched.")
    sys.exit(1)
print("Self-check passed. CapCut was not touched.")
print("Not checked here: the macOS permissions (Accessibility, Automation, Screen Recording), your CapCut menu language")
print("and the timecode position on your screen. Claude checks those with you the first time you run /reel-cut.")
