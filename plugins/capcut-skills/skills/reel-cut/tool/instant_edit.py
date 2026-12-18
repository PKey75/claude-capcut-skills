#!/usr/bin/env python3
"""INSTANT mode = FAST mode with the reload hidden. Freezes the screen (curtain: a screenshot shown above everything),
goes Home, writes the cut, reopens the project with a click on its CACHED tile position (no OCR), waits for the project
to open, then drops the curtain: the viewer sees the timeline jump from before to after, never the Home screen.

usage: python3 instant_edit.py "<folder>" "<project>" keeps.json [--jcuts]
       python3 instant_edit.py "<folder>" "<project>" --restore <backup>
       python3 instant_edit.py "<folder>" "<project>" --then <command ...> [:: <command ...>]
         (--then: run other tools' writes, for example auto-caption's, while the project is closed; always last)
Tile position cache: tile_cache.json (filled on the first run by OCR, like fast_edit.py).
"""
import argparse, glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import capcut_live as CL, live_cut as L, fast_edit as F, config as CFG

CACHE = os.path.join(CFG.HOME_DIR, "tile_cache.json")
T = {}


def mark(k, t0):
    T[k] = round(time.time() - t0, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("tile"); ap.add_argument("keeps", nargs="?")
    ap.add_argument("--restore"); ap.add_argument("--jcuts", action="store_true"); ap.add_argument("--no-curtain", action="store_true")
    ap.add_argument("--then", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    then_failed = 0
    cand = [os.path.join(CL.ROOT, a.folder), os.path.join(CL.ROOT, a.tile)]
    p = next((c for c in cand if os.path.isdir(c)), None) or sys.exit("STOP: project folder not found")
    # prepare the new draft BEFORE touching CapCut (all slow work happens off screen)
    keeps = ovl = None
    if not a.restore and a.keeps:
        keeps = [k[:2] for k in json.load(open(a.keeps))]
        if a.jcuts:
            import jcuts as J
            media = json.load(open(os.path.join(p, "draft_info.json")))["materials"]["videos"][0]["path"]
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-ac", "1", "-ar", "16000", "/tmp/capcut_jcut.wav"], check=True)
            ovl = J.overlaps("/tmp/capcut_jcut.wav", keeps)
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    t0 = time.time()
    F.front()
    cur = None
    try:
        if not a.no_curtain:
            for f in ("/tmp/capcut_curtain_up",):
                if os.path.exists(f): os.remove(f)
            subprocess.run(["screencapture", "-x", "/tmp/capcut_freeze.png"])
            cur = subprocess.Popen([CFG.tool("curtain"), "/tmp/capcut_freeze.png"])
            while not os.path.exists("/tmp/capcut_curtain_up"): time.sleep(0.01)
        mark("curtain up", t0)
        L.osa('click menu item "Back to home page" of menu 1 of menu bar item "CapCut" of menu bar 1')
        t_close = time.time()
        while os.path.exists(os.path.join(p, ".locked")):
            time.sleep(0.02)
            if time.time() - t_close > 8:
                sys.exit("STOP: the project did not close within 8 s. The menu click failed: check the Accessibility permission and that CapCut's menus are in English.")
        mark("project closed", t0)
        for _ in range(100):                      # CapCut may rename the folder to the project name on close
            time.sleep(0.02)
            q = next((c for c in cand if os.path.isdir(c)), None)
            if q and os.path.exists(os.path.join(q, "draft_info.json")): p = q; break
        time.sleep(0.12)                          # let its last save finish
        if a.restore:
            for src in [os.path.join(a.restore, "draft_info.json")] + glob.glob(os.path.join(a.restore, "Timelines", "*", "draft_info.json")):
                shutil.copy2(src, os.path.join(p, os.path.relpath(src, a.restore)))
        elif a.then:
            cmds, cur_cmd = [], []
            for x in a.then:
                if x == "::":
                    if cur_cmd: cmds.append(cur_cmd)
                    cur_cmd = []
                else:
                    cur_cmd.append(x)
            if cur_cmd: cmds.append(cur_cmd)
            env = dict(os.environ, CAPCUT_IN_RELOAD="1")
            for c in cmds:
                r = subprocess.run(c, env=env)
                if r.returncode:
                    then_failed = r.returncode; break      # still reopen the project below
        elif keeps is not None:
            CL.backup(p)
            import jcuts as J
            for f in CL.infos(p):
                d = json.load(open(f, encoding="utf-8"))
                J.apply_jcuts(d, keeps, ovl) if a.jcuts else CL.apply_keeps(d, keeps)
                s = json.dumps(d, ensure_ascii=False, separators=(",", ":")); open(f, "w", encoding="utf-8").write(s)
        want = json.load(open(os.path.join(p, "draft_info.json")))["duration"]
        mark("written", t0)
        # The project just closed is always the FIRST tile on Home, so once one project has been learned any project can
        # use that slot without an OCR learning run. Fallback: OCR (curtain down), then cache.
        xy = cache.get(a.tile) or cache.get("_first_slot") or next(iter(cache.values()), None)
        opened = False
        if xy:
            time.sleep(0.05)
            subprocess.run([CFG.tool("click"), str(xy[0]), str(xy[1])])
            t_try = time.time()
            while time.time() - t_try < 2.5:
                if os.path.exists(os.path.join(p, ".locked")): opened = True; break
                time.sleep(0.02)
        if not opened:
            if cur: cur.kill(); cur = None
            xy = F.open_tile(a.tile)
            cache[a.tile] = list(xy); cache["_first_slot"] = list(xy); json.dump(cache, open(CACHE, "w"))
        t_open = time.time()
        while not os.path.exists(os.path.join(p, ".locked")):
            time.sleep(0.02)
            if time.time() - t_open > 8:
                if cur: cur.kill()
                sys.exit("STOP: project did not open within 8 s (tile not clicked?)")
        mark("project open", t0)
        time.sleep(0.3)                           # let the timeline draw before revealing
        if cur: cur.kill()
        mark("curtain down", t0)
        if a.then:
            print("steps (s):", T, "| project reopened")
            if then_failed:
                print("(the project was reopened; the write above stopped, see its message)")
                sys.exit(3)
            return
        tot = F.wait_total(round(want / CL.US * 30))
        ok = tot is not None
        print("steps (s):", T, "| total on timeline:", (round(tot / 30, 2) if ok else "MISMATCH"))
        if not ok:
            sys.exit(1)
    finally:
        if cur and cur.poll() is None: cur.kill()      # never leave the screen cover up, whatever happened


if __name__ == "__main__":
    main()
