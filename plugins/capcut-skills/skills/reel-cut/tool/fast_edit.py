#!/usr/bin/env python3
"""FAST mode: the whole edit in one refresh. Closes the open project (CapCut > Back to home page), writes the cut into
draft_info.json (root + Timelines copies, backup first), reopens the project by clicking its tile on Home (found by
on-screen text), then checks CapCut's total length.

usage:
  python3 fast_edit.py <folder> "<tile name>" keeps.json      keeps = [[start_s, end_s], ...] raw source seconds
  python3 fast_edit.py <folder> "<tile name>" --restore <backup folder>   put a backed-up draft back exactly
"""
import argparse, glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import capcut_live as CL
import live_cut as L
import config as CFG

TC = CFG.TIMECODE_REGION


def front():
    subprocess.run(["osascript", "-e", 'tell application "CapCut" to activate']); time.sleep(0.4)


def go_home(p):
    L.osa('click menu item "Back to home page" of menu 1 of menu bar item "CapCut" of menu bar 1')
    for _ in range(40):
        time.sleep(0.15)
        if not os.path.exists(os.path.join(p, ".locked")):
            time.sleep(0.6)  # let CapCut finish saving / renaming
            return
    sys.exit("STOP: project didn't close")


def open_tile(name):
    """Find the project tile on Home by its label (OCR of the CapCut window only; full-screen OCR misses the small
    labels) and click its thumbnail with a real mouse click."""
    shot = "/tmp/capcut_home.png"
    for _ in range(20):
        r = subprocess.run(["osascript", "-e", 'tell application "System Events" to tell process "CapCut" to get {position, size} of (first window whose name is "CapCut")'],
                           capture_output=True, text=True).stdout.replace(",", " ").split()
        if len(r) == 4:
            wx, wy, ww, wh = map(int, r)
            subprocess.run(["screencapture", "-x", "-R", f"{wx},{wy},{ww},{wh}", shot])
            f = subprocess.run([os.path.join(HERE, "ocrfind"), shot, name], capture_output=True, text=True).stdout.split()
            if f:
                fr = subprocess.run(["osascript", "-e", 'tell application "System Events" to get name of first process whose frontmost is true'],
                                    capture_output=True, text=True).stdout.strip()
                if fr != "CapCut": sys.exit(f"STOP: {fr} is in front, not CapCut; not clicking (another app is in use)")
                x, y = wx + int(f[0]) // 2, wy + int(f[1]) // 2      # Retina image pixels -> screen points
                subprocess.run([os.path.join(HERE, "click"), str(x + 40), str(y - 75)])  # the thumbnail above the label
                return (x + 40, y - 75)
        time.sleep(0.3)
    sys.exit(f"STOP: tile '{name}' not found on Home")


def _find_tc():
    """Where the timecode is right now (CapCut window found on screen). None when it cannot be found yet."""
    try:
        import capcut_screen as S
        return S.regions()["tc"]
    except (SystemExit, Exception):
        return None


def wait_total(want_frames, fps=30):
    tc = None
    for _ in range(40):
        time.sleep(0.25)
        if tc is None:
            tc = _find_tc()
        try:
            pos, tot = L.read_tc(tc or TC, fps)
        except SystemExit:
            continue
        if want_frames is None or abs(tot - want_frames) <= 1:
            return tot
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("tile"); ap.add_argument("keeps", nargs="?")
    ap.add_argument("--restore")
    ap.add_argument("--jcuts", action="store_true", help="also apply J-cuts (audio on 2 tracks, picture ends 1-4 frames early)")
    a = ap.parse_args()
    cand = [os.path.join(CL.ROOT, a.folder), os.path.join(CL.ROOT, a.tile)]
    p = next((c for c in cand if os.path.isdir(c)), None) or sys.exit("STOP: project folder not found")
    t0 = time.time()
    front(); go_home(p)
    # CapCut renames the draft folder to the project name when the project closes
    if not os.path.isdir(p):
        p = next((c for c in cand if os.path.isdir(c)), None) or sys.exit("STOP: folder vanished after close")
    if a.restore:
        for src in [os.path.join(a.restore, "draft_info.json")] + glob.glob(os.path.join(a.restore, "Timelines", "*", "draft_info.json")):
            dst = os.path.join(p, os.path.relpath(src, a.restore)); shutil.copy2(src, dst)
        want = json.load(open(os.path.join(p, "draft_info.json")))["duration"]
    else:
        b = CL.backup(p); print("backup:", b)
        keeps = [k[:2] for k in json.load(open(a.keeps))]
        ovl = None
        if a.jcuts:
            import jcuts as J
            media = json.load(open(os.path.join(p, "draft_info.json")))["materials"]["videos"][0]["path"]
            wav = "/tmp/capcut_jcut.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-ac", "1", "-ar", "16000", wav], check=True)
            ovl = J.overlaps(wav, keeps); print("J-cut overlaps (frames):", ovl)
        for f in CL.infos(p):
            d = json.load(open(f, encoding="utf-8"))
            want = J.apply_jcuts(d, keeps, ovl) if a.jcuts else CL.apply_keeps(d, keeps)
            s = json.dumps(d, ensure_ascii=False, separators=(",", ":")); json.loads(s); open(f, "w", encoding="utf-8").write(s)
    want_f = round(want / CL.US * 30)
    open_tile(a.tile)
    tot = wait_total(want_f)
    dt = time.time() - t0
    if tot is None:
        sys.exit(f"STOP: reopened but total isn't {want_f/30:.2f}s ({dt:.1f}s)")
    print(f"done: {tot/30:.2f}s on the timeline, {dt:.1f}s total")


if __name__ == "__main__":
    main()
