#!/usr/bin/env python3
"""capcut-find: find a CapCut project by name on this Mac. Read only. Standard library only.

  capcut_find.py                 15 newest projects (* = open in CapCut now)
  capcut_find.py <name>          projects whose name matches (case, spaces, part of the name all fine)
  capcut_find.py <name> --info   details of the best match: length, last edited, folder, cover
  capcut_find.py <name> --reveal show the best match's folder in Finder
  capcut_find.py --all           every project
  capcut_find.py --where         where CapCut keeps its projects on this Mac
"""
import glob, json, os, re, subprocess, sys, time

HOME = os.path.expanduser("~")


def user_data_dirs():
    return [os.path.join(HOME, "Movies", "CapCut", "User Data"),
            os.path.join(HOME, "Library", "Containers", "com.lemon.lvoverseas", "Data", "Movies", "CapCut", "User Data")]


def drafts_root():
    """CAPCUT_DRAFTS env, else the folder set in CapCut > Settings (currentCustomDraftPath), else the default."""
    env = os.environ.get("CAPCUT_DRAFTS")
    if env and os.path.isdir(env):
        return env
    for ud in user_data_dirs():
        cfg = os.path.join(ud, "Config", "globalSetting")
        if os.path.isfile(cfg):
            for line in open(cfg, encoding="utf-8", errors="ignore"):
                m = re.match(r"\s*currentCustomDraftPath\s*=\s*(.+?)\s*$", line)
                if m and os.path.isdir(m.group(1)):
                    return m.group(1)
        d = os.path.join(ud, "Projects", "com.lveditor.draft")
        if os.path.isdir(d):
            return d
    sys.exit("STOP: could not find CapCut's projects. Open CapCut > Settings > Projects to see the folder, "
             "then run again with CAPCUT_DRAFTS=\"<that folder>\".")


def capcut_started():
    """When the running CapCut was launched (epoch s); None if it is not running."""
    try:
        pid = subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True, text=True).stdout.split()
        if not pid:
            return None
        t = subprocess.run(["ps", "-o", "lstart=", "-p", pid[0]], capture_output=True, text=True,
                           env=dict(os.environ, LC_ALL="C")).stdout.strip()
        return time.mktime(time.strptime(t, "%a %b %d %H:%M:%S %Y"))
    except Exception:
        return None


def projects():
    root, start, out = drafts_root(), capcut_started(), []
    for meta in glob.glob(os.path.join(glob.escape(root), "*", "draft_meta_info.json")):
        d = os.path.dirname(meta)
        try:
            m = json.load(open(meta, encoding="utf-8"))
        except Exception:
            m = {}
        name = m.get("draft_name") or os.path.basename(d)
        files = [os.path.join(d, "draft_info.json"), os.path.join(d, "draft_content.json"), meta]
        t = max(os.path.getmtime(f) for f in files if os.path.isfile(f))
        lk = os.path.join(d, ".locked")   # CapCut leaves old ones behind: only count locks since this launch
        is_open = start is not None and os.path.exists(lk) and os.path.getmtime(lk) >= start - 5
        out.append(dict(name=name, folder=d, open=is_open, edited=t,
                        length=(m.get("tm_duration") or 0) / 1e6, cover=os.path.join(d, "draft_cover.jpg")))
    return sorted(out, key=lambda x: -x["edited"])


key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def search(q, P):
    """Exact name first, then same letters ignoring case/spaces/symbols, then part of the name."""
    for test in (lambda n: n == q, lambda n: n.lower() == q.lower(), lambda n: key(n) == key(q)):
        hit = [p for p in P if test(p["name"])]
        if hit:
            return hit, True
    return [p for p in P if key(q) and key(q) in key(p["name"])], False


def when(t):
    return time.strftime("%d %b %Y %H:%M", time.localtime(t))


def mmss(s):
    return f"{int(s // 60)}:{int(s % 60):02d}" if s else "-"


def show(P, limit):
    for p in (P if limit is None else P[:limit]):
        print(f"{'*' if p['open'] else ' '} {when(p['edited'])}  {mmss(p['length']):>6}  {p['name']}")
    if limit is not None and len(P) > limit:
        print(f"  ... {len(P) - limit} more (--all)")


def main():
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        sys.exit(__doc__)
    if "--where" in a:
        print(drafts_root()); return
    P = projects()
    q = " ".join(x for x in a if not x.startswith("--"))
    if not q:
        print(f"{len(P)} CapCut projects in {drafts_root()}\n  edited             length  name   (* = open in CapCut now)")
        if not P:
            print("  none yet: make a project in CapCut first. If your projects live somewhere else, see --where.")
        show(P, None if "--all" in a else 15); return
    hit, exact = search(q, P)
    if not hit:
        print(f"No project matches '{q}'. Newest projects:"); show(P, 10); sys.exit(1)
    if len(hit) > 1 or not ("--info" in a or "--reveal" in a):
        label = "projects are called" if exact else "project names contain"
        if len(hit) > 1:
            print(f"{len(hit)} {label} '{q}':")
        elif exact:
            print(f"Found '{hit[0]['name']}':")
        else:
            print(f"No project is called exactly '{q}'. The closest is '{hit[0]['name']}'. "
                  f"Ask the user before using it:")
        show(hit, None if "--all" in a else 15)
        if len(hit) > 1:
            print("Newest first. Rename the one you want in CapCut to tell them apart.")
    p = hit[0]
    if "--info" in a:
        print(f"\n{p['name']}\n  open in CapCut: {'yes' if p['open'] else 'no'}\n  last edited:    {when(p['edited'])}"
              f"\n  length:         {mmss(p['length'])}\n  folder:         {p['folder']}"
              + (f"\n  cover:          {p['cover']}" if os.path.isfile(p['cover']) else ""))
    if "--reveal" in a:
        subprocess.run(["open", "-R", os.path.join(p["folder"], "draft_meta_info.json")])
        print(f"Showing {p['name']} in Finder.")


if __name__ == "__main__":
    main()
