#!/usr/bin/env python3
"""Rough cut + J-cuts in two commands.

  python3 reel_cut.py analyze "<folder or project>"            -> numbered phrases (cached per clip: 2nd run is instant)
  python3 reel_cut.py cut "<folder>" "<project>" "1,2,5-9,12" [--jcuts]
        phrase numbers to keep -> exact pieces (trim.py refine) -> restart pass (automatic: a piece the next piece
        says again is dropped) -> trim.py check -> INSTANT on-screen cut (+ J-cuts) -> caption plan in the background

Cache: data/reel-cache/<clip stem>/ (reel.wav, phrases.json, rough.json, keeps.json, pieces.txt, caption_plan.json).
"""
import difflib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import capcut_live as CL, config as CFG
PY = CFG.WHISPER_PYTHON
CACHE = os.path.join(CFG.DATA, "reel-cache")


def clip_of(folder):
    p = CL.proj(folder)
    d = json.load(open(CL.infos(p)[0]))
    main = next(tr for tr in d["tracks"] if tr["type"] == "video")
    vm = {m["id"]: m for m in d["materials"]["videos"]}
    return p, vm[main["segments"][0]["material_id"]]["path"]


def cache_dir(clip):
    c = os.path.join(CACHE, os.path.splitext(os.path.basename(clip))[0]); os.makedirs(c, exist_ok=True); return c


def analyze(folder):
    p, clip = clip_of(folder); c = cache_dir(clip)
    wav, ph = os.path.join(c, "reel.wav"), os.path.join(c, "phrases.json")
    if not os.path.exists(wav): subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-ac", "1", "-ar", "16000", wav], check=True)
    if not os.path.exists(ph): subprocess.run([PY, os.path.join(HERE, "phrases.py"), wav, ph], check=True, capture_output=True)
    P = json.load(open(ph))["phrases"]
    print(f"clip {os.path.basename(clip)} · {len(P)} phrases · cache {os.path.relpath(c, HERE)}")
    for k, x in enumerate(P, 1): print(f"{k:3d} {x['s']:7.2f}-{x['e']:7.2f} | {x['text']}")


def parse_nums(spec):
    out = []
    for part in spec.replace(" ", "").split(","):
        if "-" in part: a, b = map(int, part.split("-")); out += list(range(a, b + 1))
        elif part: out.append(int(part))
    return out


def words(t): return re.sub(r"[^a-z0-9' ]", " ", t.lower()).split()


def is_restart(a, b):
    """Piece a is a false start of piece b: a's words reappear at b's start (doubled start, cut-off word, half line)."""
    wa, wb = words(a), words(b)
    if len(wa) < 2 or not wb: return False
    head = wb[:len(wa) + 2]
    if " ".join(wa[:-1]) and " ".join(head).startswith(" ".join(wa[:-1])): return True
    return difflib.SequenceMatcher(None, wa, head).ratio() >= 0.72


def cut(folder, project, spec, jcuts):
    p, clip = clip_of(folder); c = cache_dir(clip)
    wav, P = os.path.join(c, "reel.wav"), json.load(open(os.path.join(c, "phrases.json")))["phrases"]
    keep = parse_nums(spec)
    rough = [[P[k - 1]["s"], P[k - 1]["e"]] for k in keep]
    rp, kp, sp = os.path.join(c, "rough.json"), os.path.join(c, "keeps.json"), os.path.join(c, "spec.txt")
    if os.path.exists(sp) and open(sp).read() == spec and os.path.exists(kp):     # same plan (e.g. adding J-cuts): no re-analysis
        return apply(p, project, kp, jcuts, clip, c, json.load(open(kp)), [], [], None)
    json.dump(rough, open(rp, "w"))
    subprocess.run([sys.executable, os.path.join(HERE, "trim.py"), "refine", wav, rp, kp], check=True, capture_output=True)
    keeps = json.load(open(kp))
    out = subprocess.run([PY, os.path.join(HERE, "transcribe_pieces.py"), clip, json.dumps(keeps)], capture_output=True, text=True).stdout
    texts = [ln.split("|", 1)[1].strip() if "|" in ln else "" for ln in out.splitlines() if re.match(r"\s*\d+ ", ln)]
    drop = {i for i in range(len(texts) - 1) if is_restart(texts[i], texts[i + 1])}
    keeps = [k for i, k in enumerate(keeps) if i not in drop]
    json.dump(keeps, open(kp, "w"))
    open(os.path.join(c, "pieces.txt"), "w").write(out)
    open(sp, "w").write(spec)
    chk = subprocess.run([sys.executable, os.path.join(HERE, "trim.py"), "check", wav, kp], capture_output=True, text=True)
    apply(p, project, kp, jcuts, clip, c, keeps, texts, drop, chk)


def apply(p, project, kp, jcuts, clip, c, keeps, texts, drop, chk):
    total = sum(e - s for s, e in keeps)
    print(f"{len(keeps)} pieces, {total:.1f} s" + (f" · restarts dropped: {', '.join(texts[i][:40] for i in sorted(drop))}" if drop else "")
          + ("" if chk is None or chk.returncode == 0 else f"\nCHECK: {chk.stdout.strip()[-400:]}"))
    args = [sys.executable, os.path.join(HERE, "instant_edit.py"), os.path.basename(p), project, kp] + (["--jcuts"] if jcuts else [])
    r = subprocess.run(args, capture_output=True, text=True)
    print((r.stdout.strip().splitlines() or [""])[-1] if r.returncode == 0 else "CUT FAILED: " + (r.stderr or r.stdout).strip()[-300:])
    subprocess.Popen(f'"{PY}" "{os.path.join(HERE, "caption_plan.py")}" "{clip}" "{kp}" > "{os.path.join(c, "caption_plan.json")}" 2>/dev/null',
                     shell=True)


if __name__ == "__main__":
    if sys.argv[1] == "analyze": analyze(sys.argv[2])
    elif sys.argv[1] == "cut": cut(sys.argv[2], sys.argv[3], sys.argv[4], "--jcuts" in sys.argv)
    else: sys.exit(__doc__)
