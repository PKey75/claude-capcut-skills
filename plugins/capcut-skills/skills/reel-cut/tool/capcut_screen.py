#!/usr/bin/env python3
"""Find CapCut's editor regions wherever the window is: window bounds via System Events,
then OCR the window: the timecode pair ("00:00:01:15 00:00:45:28") and the "Player" label -> player rectangle.
Writes /tmp/capcut_regions.json {"tc": "x,y,w,h", "player": "x,y,w,h", "win": [...]} in screen points."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG
HERE = os.path.dirname(os.path.abspath(__file__))


def regions():
    r = subprocess.run(["osascript", "-e", 'tell application "System Events" to tell process "CapCut" to get {position, size} of every window'],
                       capture_output=True, text=True).stdout.replace(",", " ").split()
    nums = list(map(int, r)); wins = [nums[i:i + 4] for i in range(0, len(nums) - 3, 4)]
    wx, wy, ww, wh = max(wins, key=lambda w: w[2] * w[3])
    subprocess.run(["screencapture", "-x", "-R", f"{wx},{wy},{ww},{wh}", "/tmp/capcut_win.png"])
    out = subprocess.run([CFG.tool("ocrboxes"), "/tmp/capcut_win.png"], capture_output=True, text=True).stdout.splitlines()
    boxes = []
    for ln in out:
        p = ln.split(" ", 4)
        if len(p) == 5: boxes.append((int(p[0]) / 2, int(p[1]) / 2, int(p[2]) / 2, int(p[3]) / 2, p[4]))
    tcs = [b for b in boxes if re.search(r"\d\d:\d\d:\d\d:\d\d", b[4])]
    tcs.sort(key=lambda b: (b[1], b[0]))
    if not tcs: sys.exit("STOP: no timecode on screen")
    t = max(tcs, key=lambda b: b[1])            # the player's timecode is the lowest one
    tc = (wx + t[0] - 6, wy + t[1] - 6, 300, t[3] + 12)
    lab = next((b for b in boxes if b[4].startswith("Player")), None)
    top = wy + (lab[1] + lab[3] + 30 if lab else 80)
    left = wx + (lab[0] - 8 if lab else ww * 0.55)
    player = (left, top, wx + ww - left - 10, wy + t[1] - 12 - top)
    res = {"tc": ",".join(str(int(v)) for v in tc), "player": ",".join(str(int(v)) for v in player), "win": [wx, wy, ww, wh]}
    json.dump(res, open("/tmp/capcut_regions.json", "w"))
    return res


if __name__ == "__main__":
    print(regions())
