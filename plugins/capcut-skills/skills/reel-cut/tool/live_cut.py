#!/usr/bin/env python3
"""Live, closed-loop cutting in the OPEN CapCut project (no reload).
Every playhead move is checked by reading CapCut's timecode on screen (ocr binary, macOS Vision) and corrected
until it is on the exact frame; every cut is checked against the expected new total. Stops on any mismatch.

usage: python3 live_cut.py keeps.json [--fps 30] [--tc-region x,y,w,h] [--only N]   (default region: config.json)
keeps.json = [[start_s, end_s], ...] in RAW source seconds (timeline must still be the untouched raw clip).
Pads 1 frame before and after each kept piece. Works from the end backwards.
"""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config as CFG
OCR = os.path.join(HERE, "ocr")
SHOT = "/tmp/capcut_tc.png"


def osa(body):
    r = subprocess.run(["osascript", "-"], input='tell application "System Events" to tell process "CapCut"\n' + body + "\nend tell\n",
                       text=True, capture_output=True)
    if r.returncode:
        sys.exit("osascript: " + r.stderr.strip())


def read_tc(region, fps):
    for _ in range(4):
        subprocess.run(["screencapture", "-x", "-R", region, SHOT])
        t = subprocess.run([OCR, SHOT], capture_output=True, text=True).stdout
        m = re.findall(r"(\d\d):(\d\d):(\d\d):(\d\d)", t)
        if len(m) >= 2:
            f = lambda g: ((int(g[0]) * 60 + int(g[1])) * 60 + int(g[2])) * int(fps) + int(g[3])
            return f(m[0]), f(m[1])
        time.sleep(0.2)
    sys.exit("STOP: can't read the timecode (is CapCut in front, same layout?) OCR said: " + t)


def step(n):
    if n == 0:
        return
    code = 124 if n > 0 else 123
    osa(f"repeat {abs(n)} times\nkey code {code}\ndelay 0.012\nend repeat")


def goto(target, region, fps):
    for _ in range(8):
        pos, total = read_tc(region, fps)
        if pos == target:
            return total
        step(target - pos)
        time.sleep(0.25)
    sys.exit(f"STOP: playhead won't land on frame {target}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keeps")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--tc-region", default=CFG.TIMECODE_REGION)
    ap.add_argument("--only", type=int, default=0)
    a = ap.parse_args()
    fps, reg = a.fps, a.tc_region
    subprocess.run(["osascript", "-e", 'tell application "CapCut" to activate']); time.sleep(0.6)
    pos, total = read_tc(reg, fps)
    keeps = [[max(0, round(s * fps) - 1), round(e * fps) + 1] for s, e in json.load(open(a.keeps))]
    rem, prev = [], 0
    for s, e in keeps:
        if s > prev:
            rem.append([prev, s])
        prev = e
    if prev < total:
        rem.append([prev, total])
    rem = sorted(rem, reverse=True)
    if a.only:
        rem = rem[:a.only]
    print(f"timeline {total} frames ({total/fps:.2f}s), {len(rem)} cuts, final ~{(total-sum(y-x for x,y in rem))/fps:.1f}s")
    for i, (x, y) in enumerate(rem, 1):
        cur_total = goto(y, reg, fps) if y < total else read_tc(reg, fps)[1]
        if y < cur_total:
            osa('click menu item "Split" of menu 1 of menu bar item "Edit" of menu bar 1'); time.sleep(0.4)
        if x == 0:
            # W does nothing from the very first frame, and Q exactly ON a split does nothing:
            # Q one frame before the split deletes 0..split-1 (leaves 1 frame = the 1-frame lead).
            goto(y - 1, reg, fps)
            osa('keystroke "q"'); time.sleep(0.6)
            y -= 1
        else:
            goto(x, reg, fps)
            osa('keystroke "w"'); time.sleep(0.6)
        pos, new_total = read_tc(reg, fps)
        want = cur_total - (y - x)
        ok = abs(new_total - want) <= 1
        print(f"cut {i}/{len(rem)}: removed {x/fps:7.2f}-{y/fps:7.2f}s  total {new_total/fps:6.2f}s (want {want/fps:6.2f}) {'ok' if ok else 'MISMATCH'}")
        if not ok:
            sys.exit("STOP: total doesn't match, check CapCut (Cmd+Z undoes the last step)")
        total = new_total
    print("done, final", round(total / fps, 2), "s")


if __name__ == "__main__":
    main()
