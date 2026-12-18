#!/usr/bin/env python3
"""CapCut project-file tool.

Adds a text layer to a CapCut project by cloning an existing text layer, so the look (font, preset,
animation) stays the same and only the words, start and length change. Edits draft_info.json in the
project root AND every Timelines/<id>/draft_info.json. Backs the whole project up first.

Usage:
  python3 capcut_live.py status  "<project folder>"
  python3 capcut_live.py addtext "<project folder>" "WORDS" --at 2 --dur 2
  python3 capcut_live.py copy    "<project folder>" "<new folder>"     (a new draft folder)
"""
import argparse, copy, json, os, shutil, sys, time, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as CFG

ROOT = CFG.CAPCUT_PROJECTS
BACKUPS = os.path.join(CFG.DATA, "capcut-backups")
US = 1_000_000  # CapCut times are microseconds


def proj(name):
    p = os.path.join(ROOT, name)
    if not os.path.isdir(p):
        sys.exit(f"STOP: no project folder '{name}'")
    return p


def infos(p):
    out = [os.path.join(p, "draft_info.json")]
    tl = os.path.join(p, "Timelines")
    if os.path.isdir(tl):
        for d in os.listdir(tl):
            f = os.path.join(tl, d, "draft_info.json")
            if os.path.isfile(f):
                out.append(f)
    return [f for f in out if os.path.isfile(f)]


def backup(p):
    os.makedirs(BACKUPS, exist_ok=True)
    dst = os.path.join(BACKUPS, os.path.basename(p) + time.strftime("__%Y%m%d-%H%M%S"))
    shutil.copytree(p, dst)
    return dst


def new_id():
    return str(uuid.uuid4()).upper()


def add_text(d, text, at, dur):
    texts = d.get("materials", {}).get("texts", [])
    if not texts:
        sys.exit("STOP: the project has no text layer to clone. Add one text layer (any preset) in CapCut first.")
    src_tr = next((t for t in d["tracks"] if t.get("type") == "text" and t.get("segments")), None)
    if not src_tr:
        sys.exit("STOP: no text track found.")
    seg = copy.deepcopy(src_tr["segments"][0])
    mat = copy.deepcopy(next(m for m in texts if m["id"] == seg["material_id"]))
    mat["id"] = new_id()
    # swap the words inside CapCut's rich-text JSON, keep every style
    try:
        c = json.loads(mat["content"])
        old = c.get("text", "")
        c["text"] = text
        for s in c.get("styles", []):
            s["range"] = [0, len(text)]
        mat["content"] = json.dumps(c, ensure_ascii=False)
    except Exception:
        old = None
    seg["id"] = new_id()
    seg["material_id"] = mat["id"]
    seg["target_timerange"] = {"start": int(at * US), "duration": int(dur * US)}
    # extra materials referenced by the segment (animations etc.): clone them so the copy is independent
    mats = d["materials"]
    new_refs = []
    for ref in seg.get("extra_material_refs", []):
        for kind, lst in mats.items():
            if isinstance(lst, list):
                hit = next((m for m in lst if isinstance(m, dict) and m.get("id") == ref), None)
                if hit:
                    cl = copy.deepcopy(hit); cl["id"] = new_id(); lst.append(cl); new_refs.append(cl["id"]); break
        else:
            new_refs.append(ref)
    seg["extra_material_refs"] = new_refs
    texts.append(mat)
    d["tracks"].append({"attribute": 0, "flag": 0, "id": new_id(), "is_default_name": True, "name": "",
                        "segments": [seg], "type": "text"})
    end = int((at + dur) * US)
    if d.get("duration", 0) < end:
        d["duration"] = end
    return old


def clone_extra(d, refs):
    out = []
    for ref in refs:
        for kind, lst in d["materials"].items():
            if isinstance(lst, list):
                hit = next((m for m in lst if isinstance(m, dict) and m.get("id") == ref), None)
                if hit:
                    cl = copy.deepcopy(hit); cl["id"] = new_id(); lst.append(cl); out.append(cl["id"]); break
        else:
            out.append(ref)
    return out


def apply_keeps(d, keeps):
    """Rebuild the main video track from (start, end) source ranges in seconds, back to back."""
    vt = next(t for t in d["tracks"] if t.get("type") == "video")
    tmpl = max(vt["segments"], key=lambda s: s["source_timerange"]["duration"])
    segs, pos = [], 0
    for a, b in keeps:
        s = copy.deepcopy(tmpl)
        s["id"] = new_id()
        dur = int(round((b - a) * US))
        s["source_timerange"] = {"start": int(round(a * US)), "duration": dur}
        s["target_timerange"] = {"start": pos, "duration": dur}
        s["extra_material_refs"] = clone_extra(d, tmpl.get("extra_material_refs", []))
        segs.append(s); pos += dur
    vt["segments"] = segs
    d["duration"] = pos
    return pos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["status", "addtext", "copy", "cut"])
    ap.add_argument("project")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--at", type=float, default=2)
    ap.add_argument("--dur", type=float, default=2)
    a = ap.parse_args()
    p = proj(a.project)
    locked = os.path.exists(os.path.join(p, ".locked"))
    if a.cmd == "status":
        for f in infos(p):
            d = json.load(open(f, encoding="utf-8"))
            tr = [(t.get("type"), len(t.get("segments", []))) for t in d.get("tracks", [])]
            print(os.path.relpath(f, p), "| texts", len(d.get("materials", {}).get("texts", [])), "| tracks", tr)
        print("OPEN in CapCut (.locked)" if locked else "closed (safe to write)")
        return
    if a.cmd == "copy":
        dst = os.path.join(ROOT, a.arg)
        if os.path.exists(dst):
            sys.exit("STOP: target exists")
        shutil.copytree(p, dst, ignore=shutil.ignore_patterns(".locked"))
        for f in infos(dst):
            d = json.load(open(f, encoding="utf-8")); d["name"] = a.arg
            json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("copied to", a.arg)
        return
    b = backup(p)
    print("backup:", b, "| project open in CapCut:" , locked)
    if a.cmd == "cut":
        keeps = json.load(open(a.arg))
        for f in infos(p):
            d = json.load(open(f, encoding="utf-8"))
            tot = apply_keeps(d, keeps)
            s = json.dumps(d, ensure_ascii=False, separators=(",", ":")); json.loads(s)
            open(f, "w", encoding="utf-8").write(s)
            print(f"cut: {len(keeps)} pieces, {tot/US:.1f}s ->", os.path.relpath(f, p))
        return
    for f in infos(p):
        d = json.load(open(f, encoding="utf-8"))
        old = add_text(d, a.arg, a.at, a.dur)
        s = json.dumps(d, ensure_ascii=False, separators=(",", ":")); json.loads(s)
        open(f, "w", encoding="utf-8").write(s)
        print("added", repr(a.arg), f"at {a.at}s for {a.dur}s (cloned from {old!r}) ->", os.path.relpath(f, p))


if __name__ == "__main__":
    main()
