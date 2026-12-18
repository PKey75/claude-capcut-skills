#!/usr/bin/env python3
"""auto-caption: turn a caption preset from CapCut's "My presets" into captions for the whole video.
Every caption is a real text layer cloned from your own preset. This is NOT CapCut's auto captions button.

  python3 ppc.py selfcheck                              safe check of this Mac (opens no project, changes nothing)
  python3 ppc.py presets [text] [--all]                 the preset names in your CapCut library, newest first
  python3 ppc.py find    [text] [--all]                 your CapCut projects, newest first (* = open in CapCut now)
  python3 ppc.py add     <project> "<preset name>" ...  load preset(s) from the CapCut library onto the project (no dragging)
  python3 ppc.py inspect <project>                      the preset on the timeline: text slots, layout (lines | row), position
  python3 ppc.py words   <project> [wrong=right ...]    word timings of the cut timeline -> words.json   (needs the speech model)
  python3 ppc.py plan    <project> [--max 16]           draft caption plan -> caps.json  (Claude then edits it)
  python3 ppc.py check   <project> [--max 16]           every line <= max, every word used once, in order
  python3 ppc.py build   <project> [--write] [--xfade]  one clone of the preset per caption, preset removed, own track
                                                         (--xfade: the crossfade below too, in the same write)
  python3 ppc.py save    <project>                      CapCut saves a project only when it closes: close + reopen it
  python3 ppc.py xfade   <project> [--write] [--no-fade]  two alternating tracks + Fade In/Out crossfade

<project> = the project's name as CapCut shows it (case, spaces and part of the name are fine), or "open".
Write steps need the project CLOSED in CapCut (home screen); they back the project up first.
Backups and the plan files live next to this skill, in data/ (data/capcut-backups, data/cache/<project folder>/).
caps.json = [{"start": s, "end": s, "lines": ["top line", "bottom line"], "kind": "2" | "1" | "w"}, ...]
  kind 2 = two lines, 1 = one line, w = one word (or a tight pair) alone and 25 % bigger: the word-by-word moments.

Made for a 30 fps project with English speech, on a Mac with Apple Silicon."""
import copy, difflib, glob, json, os, platform, re, shutil, struct, subprocess, sys, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
DATA = os.environ.get("AUTO_CAPTION_DATA") or os.path.join(
    os.path.expanduser(os.environ.get("CAPCUT_SKILLS_HOME", "~/.capcut-skills")), "auto-caption")
BACKUPS = os.path.join(DATA, "capcut-backups")
CACHE = os.path.join(DATA, "cache")
US, FR = 1_000_000, 1_000_000 / 30
UU = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
nid = lambda: str(uuid.uuid4()).upper()
key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
# crossfade, in frames (and seconds for LONG and TAIL): see cmd_xfade
LEAD, OVER, FADE, LONG, TAIL = 4, 3, 2, 1.5, 0.5


# ------------------------------------------------------------------ where CapCut keeps things on this Mac
def user_data_dirs():
    return [os.path.join(HOME, "Movies", "CapCut", "User Data"),
            os.path.join(HOME, "Library", "Containers", "com.lemon.lvoverseas", "Data", "Movies", "CapCut", "User Data")]


_ROOT = None


def root(stop=True):
    """The projects folder: CAPCUT_DRAFTS env, else the folder set in CapCut > Settings, else the default."""
    global _ROOT
    if _ROOT:
        return _ROOT
    env = os.environ.get("CAPCUT_DRAFTS")
    if env and os.path.isdir(env):
        _ROOT = env; return _ROOT
    for ud in user_data_dirs():
        cfg = os.path.join(ud, "Config", "globalSetting")
        if os.path.isfile(cfg):
            for line in open(cfg, encoding="utf-8", errors="ignore"):
                m = re.match(r"\s*currentCustomDraftPath\s*=\s*(.+?)\s*$", line)
                if m and os.path.isdir(m.group(1)):
                    _ROOT = m.group(1); return _ROOT
        d = os.path.join(ud, "Projects", "com.lveditor.draft")
        if os.path.isdir(d):
            _ROOT = d; return _ROOT
    if stop:
        sys.exit("STOP: could not find CapCut's projects on this Mac. Open CapCut > Settings > Projects to see the folder, "
                 "then run again with CAPCUT_DRAFTS=\"<that folder>\" in front of the command.")
    return None


def library():
    """The folder of "My presets": CAPCUT_PRESETS env, else CapCut's own. None when there is none yet."""
    env = os.environ.get("CAPCUT_PRESETS")
    if env and os.path.isdir(env):
        return env
    for ud in user_data_dirs():
        d = os.path.join(ud, "Presets", "Combination", "Presets")
        if os.path.isdir(d):
            return d
    return None


def library_presets():
    """[(name as CapCut shows it, its draft file, saved time)] newest first."""
    L = library()
    out = []
    if L:
        for n in os.listdir(L):
            f = os.path.join(L, n, "preset_draft", "draft_content.json")
            if os.path.isfile(f):
                out.append((n, f, os.path.getmtime(os.path.join(L, n))))
    return sorted(out, key=lambda x: -x[2])


NO_STYLE = ("No caption style yet? Build your own in CapCut and save it as a preset (README.md, \"The first commands to try\", "
            "step 4), or use ready-made ones (KEY-PLUGS-GUIDE.md). Both files are in the folder you downloaded.")
NO_PRESETS = ("STOP: no saved presets found in CapCut on this Mac. Save your caption as a preset in CapCut first; "
              "it then shows under \"My presets\". Type that name here.\n" + NO_STYLE)


def find_library_preset(name):
    """The preset the user named: exact name, then ignoring case, then ignoring spaces and symbols.
    A name that does not exist stops with the names that do."""
    P = library_presets()
    if not P:
        sys.exit(NO_PRESETS)
    for test in (lambda n: n == name, lambda n: n.lower() == name.lower(), lambda n: key(n) == key(name) and key(name)):
        hit = [x for x in P if test(x[0])]
        if len(hit) == 1:
            return hit[0]
        if len(hit) > 1:
            sys.exit(f"STOP: {len(hit)} presets match \"{name}\": " + ", ".join(f'"{x[0]}"' for x in hit)
                     + ". Type the name exactly as CapCut shows it.")
    names = [x[0] for x in P]
    part = [n for n in names if key(name) and key(name) in key(n)]
    close = list(dict.fromkeys(part + difflib.get_close_matches(name, names, n=8, cutoff=0.5)))[:8]
    msg = f"STOP: there is no preset called \"{name}\" in your CapCut \"My presets\"."
    if close:
        msg += "\nClosest names: " + ", ".join(f'"{n}"' for n in close)
    show = names if len(names) <= 40 else names[:25]
    msg += f"\nYour presets ({len(names)}{'' if len(show) == len(names) else ', newest 25 shown'}): " + ", ".join(f'"{n}"' for n in show)
    if len(show) < len(names):
        msg += f"\n... and {len(names) - len(show)} more: run `ppc.py presets --all`, or `ppc.py presets <part of the name>`."
    msg += "\nType the name exactly as it is shown under \"My presets\" in CapCut. A new preset has to be saved in CapCut first."
    msg += "\n" + NO_STYLE
    sys.exit(msg)


def cmd_presets(q, show_all=False):
    P = [x for x in library_presets() if not q or key(q) in key(x[0])]
    if not P:
        sys.exit(NO_PRESETS if not q else f"No preset name contains \"{q}\". Run `ppc.py presets` to see them all.")
    print(f"{len(P)} preset(s) in {library()}" + (f" matching \"{q}\"" if q else "") + ", newest first:")
    for n, f, t in (P if show_all else P[:25]):
        print(f"  {time.strftime('%d %b %Y', time.localtime(t))}  {n}")
    if len(P) > 25 and not show_all:
        print(f"  ... {len(P) - 25} more (presets --all, or presets <part of the name>)")


# ------------------------------------------------------------------ project helpers
def capcut_started():
    """Launch time of the running CapCut (epoch s), or None when CapCut is not running."""
    try:
        pid = subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True, text=True).stdout.split()
        if not pid:
            return None
        t = subprocess.run(["ps", "-o", "lstart=", "-p", pid[0]], capture_output=True, text=True,
                           env=dict(os.environ, LC_ALL="C")).stdout.strip()
        return time.mktime(time.strptime(t, "%a %b %d %H:%M:%S %Y"))
    except Exception:
        return 0


def all_projects():
    """[(name, folder, open?, modified)] newest first. Open = .locked written since CapCut last launched."""
    out = []
    start = capcut_started()
    for f in glob.glob(os.path.join(glob.escape(root()), "*", "draft_meta_info.json")):
        d = os.path.dirname(f)
        try:
            n = json.load(open(f, encoding="utf-8")).get("draft_name") or os.path.basename(d)
        except Exception:
            n = os.path.basename(d)
        t = max([os.path.getmtime(x) for x in infos(d)] or [os.path.getmtime(f)])
        lk = os.path.join(d, ".locked")
        is_open = start is not None and os.path.exists(lk) and os.path.getmtime(lk) >= start - 5
        out.append((n, d, is_open, t))
    return sorted(out, key=lambda x: -x[3])


def proj(name):
    """Exact folder or name, then case-insensitive, then a unique partial match.
    'open' / 'current' / '.' = the project open in CapCut, else the last one edited."""
    P = all_projects()
    if name.lower() in ("open", "current", "."):
        o = [x for x in P if x[2]]
        if o:
            return o[0][1]
        if P:
            print(f"(nothing open in CapCut - using the last edited: {P[0][0]})")
            return P[0][1]
        sys.exit(f"STOP: no CapCut projects found in {root()}.")
    p = os.path.join(root(), name)
    if name in os.listdir(root()) and os.path.isdir(p) and infos(p):
        return p
    for test in (lambda n: n == name, lambda n: n.lower() == name.lower(), lambda n: key(n) == key(name)):
        hit = [x for x in P if test(x[0])]
        if len(hit) == 1:
            return hit[0][1]
        if len(hit) > 1:
            sys.exit(f"STOP: {len(hit)} CapCut projects are called '{hit[0][0]}'. Ask the user to rename one of them "
                     f"in CapCut so the name is unique, then run again.")
    hit = [x for x in P if key(name) and key(name) in key(x[0])]
    near = hit or P[:8]
    sys.exit(f"STOP: no CapCut project is called exactly '{name}'. Ask the user which one they mean and use its exact name. "
             f"{'Names that contain it' if hit else 'Recent'}: " + ", ".join(f'"{x[0]}"' for x in near[:8]))


def cmd_find(q, show_all=False):
    """List projects newest first (15, or all with --all), * = open in CapCut now."""
    P = [x for x in all_projects() if not q or key(q) in key(x[0])]
    for n, d, o, t in (P if show_all else P[:15]):
        print(f"{'*' if o else ' '} {time.strftime('%d %b %H:%M', time.localtime(t))}  {n}")
    if len(P) > 15 and not show_all:
        print(f"  ... {len(P) - 15} more (find --all, or find <part of the name>)")
    if not P:
        print("No project found" + (f" with \"{q}\" in its name." if q else f" in {root()}."))


def infos(p):
    out = [os.path.join(p, "draft_info.json")] + glob.glob(os.path.join(glob.escape(p), "Timelines", "*", "draft_info.json"))
    return [f for f in out if os.path.isfile(f)]


def load(p):
    return json.load(open(infos(p)[0], encoding="utf-8"))


def save(p, d):
    if os.path.exists(os.path.join(p, ".locked")) and capcut_started() is not None:
        sys.exit("STOP: the project looks open in CapCut, so nothing was written. Go to CapCut's home screen first "
                 "(CapCut menu > Back to home page) and run this again. If the project is not open, quit CapCut and run this again.")
    os.makedirs(BACKUPS, exist_ok=True)
    dst = os.path.join(BACKUPS, os.path.basename(p) + time.strftime("__%Y%m%d-%H%M%S"))
    k = 2
    while os.path.exists(dst):
        dst = os.path.join(BACKUPS, os.path.basename(p) + time.strftime("__%Y%m%d-%H%M%S") + f"_{k}"); k += 1
    shutil.copytree(p, dst)
    out = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    json.loads(out)
    for f in infos(p):
        open(f, "w", encoding="utf-8").write(out)
    print("backup:", dst)


def cache(p):
    c = os.path.join(CACHE, os.path.basename(p)); os.makedirs(c, exist_ok=True); return c


def need(p, name, made_by):
    f = os.path.join(cache(p), name)
    if not os.path.isfile(f):
        sys.exit(f"STOP: {name} is not there yet for this project. Run `ppc.py {made_by} <project>` first.")
    return json.load(open(f, encoding="utf-8"))


# ------------------------------------------------------------------ the preset on the timeline
def preset_name(V, s):
    return (V.get(s["material_id"], {}).get("material_name") or "").split("##")[0]


def find_presets(d):
    """Every caption preset on the timeline, in timeline order (preset 0 = the first one). A preset is a compound clip
    above the main video whose tree holds text. Clips this script loaded (`add`) and clips named like a preset in the
    library are taken; a compound clip with any other name is taken only when it is the only candidate."""
    M = d["materials"]; D = {x["id"]: x for x in M.get("drafts", [])}; V = {x["id"]: x for x in M.get("videos", [])}
    def has_text(did, seen=()):
        if did not in D or did in seen: return False
        for t in D[did]["draft"]["tracks"]:
            for s in t["segments"]:
                if t["type"] == "text": return True
                if any(has_text(r, seen + (did,)) for r in s.get("extra_material_refs", [])): return True
        return False
    names = {x[0] for x in library_presets()}
    cand = []
    for ti, t in enumerate(d["tracks"]):
        if t["type"] != "video" or ti == 0 or (t.get("name") or "").startswith("captions"): continue
        for s in t["segments"]:
            refs = [r for r in s.get("extra_material_refs", []) if r in D]
            if not (refs and has_text(refs[0])): continue
            nm = preset_name(V, s)
            known = (t.get("name") or "").startswith("preset ") or nm in names or nm.startswith("My presets")
            cand.append((known, ti, s))
    if not cand:
        sys.exit("STOP: there is no caption preset on the timeline yet. Load one by name: `ppc.py add <project> \"<preset name>\"` "
                 "(the name shown under \"My presets\" in CapCut), or drag the preset onto the timeline above the video, "
                 "go back to CapCut's home screen and run this again.")
    known = [c for c in cand if c[0]]
    if not known:
        cand.sort(key=lambda z: z[2]["target_timerange"]["start"])
        if len(cand) > 1:
            print(f"(note: {len(cand)} compound clips with text sit above the video and none carries a name from your preset "
                  f"library; using the first one, \"{preset_name(V, cand[0][2])}\". To be exact, load the preset by name with `add`.)")
        known = cand[:1]
    return sorted([(ti, s) for _, ti, s in known], key=lambda z: z[1]["target_timerange"]["start"])


def tree_of(d, top):
    M = d["materials"]; D = {x["id"]: x for x in M.get("drafts", [])}
    root_id = next(r for r in top["extra_material_refs"] if r in D)
    ids = []
    def walk(did):
        if did in ids or did not in D: return
        ids.append(did)
        for t in D[did]["draft"]["tracks"]:
            for s in t["segments"]:
                for r in s.get("extra_material_refs", []): walk(r)
    walk(root_id)
    return root_id, ids


def slots(d, top):
    """Every text in the preset with its effective position (summed through the nesting) and the ROOT-level track that
    carries it (that track is what we drop for an unused slot, and whose x we move in a row layout)."""
    D = {x["id"]: x for x in d["materials"]["drafts"]}
    root_id, _ = tree_of(d, top)
    out = []
    def walk(did, x, y, sc, root_ti, depth):
        dr = D[did]["draft"]
        for ti, t in enumerate(dr["tracks"]):
            for s in t["segments"]:
                cl = s.get("clip") or {}; tf = cl.get("transform", {}); k = (cl.get("scale") or {}).get("x", 1.0)
                ex, ey = x + tf.get("x", 0) * sc, y + tf.get("y", 0) * sc
                rt = ti if depth == 0 else root_ti
                if t["type"] == "text":
                    tm = next(m for m in dr["materials"]["texts"] if m["id"] == s["material_id"])
                    cc = json.loads(tm["content"])
                    out.append(dict(text=cc["text"], mid=tm["id"], x=ex, y=ey, root_ti=rt, size=cc["styles"][0].get("size", 15),
                                    font=cc["styles"][0].get("font", {}).get("path", ""), ls=tm.get("letter_spacing", 0.0),
                                    scale=sc * k, start=s["target_timerange"]["start"]))
                for r in s.get("extra_material_refs", []):
                    if r in D: walk(r, ex, ey, sc * k, rt, depth + 1)
    walk(root_id, 0.0, 0.0, 1.0, None, 0)
    groups = {}                                     # layers at the same spot are ONE line (a glow / stroke copy): all get the words
    for s in out:
        k_ = (round(s["x"], 3), round(s["y"], 3))
        if k_ not in groups:
            groups[k_] = dict(s, mids=[s["mid"]], root_tis=[s["root_ti"]])
        else:
            groups[k_]["mids"].append(s["mid"]); groups[k_]["root_tis"].append(s["root_ti"])
    out = list(groups.values())
    dx = max(s["x"] for s in out) - min(s["x"] for s in out) if out else 0
    dy = max(s["y"] for s in out) - min(s["y"] for s in out) if out else 0
    layout = "row" if dx > dy else "lines"
    out.sort(key=(lambda s: s["x"]) if layout == "row" else (lambda s: -s["y"]))
    return layout, out


def cmd_inspect(p):
    d = load(p); V = {x["id"]: x for x in d["materials"]["videos"]}
    for pi, (ti, top) in enumerate(find_presets(d)):
        layout, sl = slots(d, top)
        print(f"preset {pi}: {preset_name(V, top) or '?'}  track {ti}  at {top['target_timerange']['start']/US:.2f}s"
              f"  position {top['clip']['transform']}  scale {top['clip']['scale']['x']:.3f}")
        print(f"   layout: {layout} ({'words side by side' if layout == 'row' else 'stacked lines, top first'}), {len(sl)} text slot(s):")
        for si, s in enumerate(sl):
            f, _ = font_file(s["font"])
            print(f"     slot {si}: {s['text']!r:24} x={s['x']:+.3f} y={s['y']:+.3f} size={s['size']:.1f} font={os.path.basename(s['font'])}"
                  f"{'' if f == s['font'] else ' (font file missing on this Mac: CapCut draws its own system font)'}"
                  f"  placeholder width {text_width(s['text'], s):.2f} of 2.0")


# ------------------------------------------------------------------ add a preset from the library (no dragging)
def cmd_add(p, names, y_text):
    """Put library presets on the project, as if the user had dragged them onto the timeline. Each lands on its own
    track above the video at 0 s, placed so its text block is centred at y_text (-0.40 = the caption zone under the
    chin on a vertical talking-head video)."""
    if not names:
        sys.exit("STOP: name at least one preset: `ppc.py add <project> \"<preset name>\"`. `ppc.py presets` lists yours.")
    picked = [find_library_preset(n) for n in names]      # every name is checked before anything is changed
    d = load(p); M = d["materials"]
    for name, f, _ in picked:
        lib = json.load(open(f, encoding="utf-8")); LM = lib["materials"]
        try:
            top = lib["tracks"][0]["segments"][0]
        except (KeyError, IndexError):
            sys.exit(f"STOP: the preset \"{name}\" is empty, so there is nothing to build captions from.")
        flat = []
        def pull(drs):
            for x in drs:
                inner = x["draft"]["materials"].get("drafts", [])
                x["draft"]["materials"]["drafts"] = []
                flat.append(x); pull(inner)
        pull(LM.get("drafts", []))
        own = set(top.get("extra_material_refs", [])) | {top["material_id"]}
        mats = {k: [x for x in v if isinstance(x, dict) and x.get("id") in own] for k, v in LM.items() if isinstance(v, list) and k != "drafts"}
        pack = {"top": top, "mats": mats, "drafts": flat}
        defined = set()
        def col(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("id", "combination_id") and isinstance(v, str) and UU.fullmatch(v): defined.add(v)
                    col(v)
            elif isinstance(o, list):
                for v in o: col(v)
        col(pack)
        m = {u: nid() for u in defined}
        pack = json.loads(UU.sub(lambda mm: m.get(mm.group(0), mm.group(0)), json.dumps(pack, ensure_ascii=False)))
        for x in pack["drafts"]:
            tok = f"##_draftpath_placeholder_{nid()}_##/subdraft/{nid()}"
            x["draft_file_path"], x["draft_cover_path"], x["draft_config_path"] = tok + "/draft_content.json", tok + "/draft_cover.jpg", tok + "/sub_draft_config.json"
        for k, v in pack["mats"].items(): M.setdefault(k, []).extend(v)
        M.setdefault("drafts", []).extend(pack["drafts"])
        seg = pack["top"]
        dur = 3 * US
        seg["target_timerange"] = {"start": 0, "duration": dur}; seg["source_timerange"] = {"start": 0, "duration": dur}
        for v in pack["mats"].get("videos", []):
            if v["id"] == seg["material_id"]: v["duration"] = max(v.get("duration", 0), dur); v["material_name"] = name
        tr = {"attribute": 0, "flag": 2, "id": nid(), "is_default_name": False, "name": "preset " + name, "segments": [seg], "type": "video"}
        last_video = max(i for i, t in enumerate(d["tracks"]) if t["type"] == "video")
        d["tracks"].insert(last_video + 1, tr)
        sl = []
        if any(r in {x["id"] for x in M["drafts"]} for r in seg.get("extra_material_refs", [])):
            _, sl = slots(d, seg)
        if not sl:
            sys.exit(f"STOP: the preset \"{name}\" holds no text layer, so it cannot carry captions. Nothing was changed. "
                     "Pick a preset that was saved from a caption (text) design. `ppc.py presets` lists yours.")
        ys = [s_["y"] for s_ in sl]
        seg.setdefault("clip", {}).setdefault("transform", {"x": 0.0, "y": 0.0})
        seg["clip"]["transform"]["y"] = y_text - (max(ys) + min(ys)) / 2
        print(f"added {name}: {len(sl)} text line(s), placed at y {seg['clip']['transform']['y']:+.3f}")
    save(p, d)


# ------------------------------------------------------------------ words
def whisper_python():
    """The Python that has mlx-whisper and numpy: the environment the reel-cut skill of this pack installs
    (~/.capcut-skills/venv). Nothing is installed a second time."""
    cands = [os.environ.get("AUTO_CAPTION_PYTHON"),
             os.path.join(os.path.expanduser(os.environ.get("CAPCUT_SKILLS_HOME", "~/.capcut-skills")), "venv", "bin", "python"),
             os.path.join(os.path.dirname(SKILL), "reel-cut", "tool", ".venv", "bin", "python"),
             os.path.join(HOME, ".claude", "skills", "reel-cut", "tool", ".venv", "bin", "python")]
    for c in cands:
        if c and os.path.exists(os.path.expanduser(c)):
            return os.path.expanduser(c)
    r = subprocess.run([sys.executable, "-c", "import mlx_whisper, numpy"], capture_output=True)
    return sys.executable if r.returncode == 0 else None


NO_WHISPER = ("STOP: the speech model environment was not found. auto-caption listens with the same environment the reel-cut "
              "skill of this pack installs (~/.capcut-skills/venv). Install reel-cut first "
              "(say: set up my CapCut skills), or set AUTO_CAPTION_PYTHON to a Python that has mlx-whisper and numpy.")


def cmd_words(p, fixes):
    d = load(p); M = d["materials"]; V = {x["id"]: x for x in M["videos"]}
    if abs((d.get("fps") or 30) - 30) > 0.01:
        print(f"(note: this project is {d.get('fps')} fps. The caption timing here is made for 30 fps projects; check the result closely.)")
    main = d["tracks"][0]["segments"]
    c = cache(p)
    job = [dict(path=re.sub(r"##_draftpath_placeholder_[^#]*_##", lambda m_: p, V[s["material_id"]]["path"]),
                a=s["source_timerange"]["start"] / US, b=(s["source_timerange"]["start"] + s["source_timerange"]["duration"]) / US,
                t0=s["target_timerange"]["start"] / US) for s in main if V.get(s["material_id"], {}).get("type") == "video"]
    if not job:
        sys.exit("STOP: the main track of this project holds no video clip, so there is nothing to listen to.")
    gone = sorted({j["path"] for j in job if not os.path.isfile(j["path"])})
    if gone:
        sys.exit("STOP: the video file of this project is not on this Mac any more: " + ", ".join(gone)
                 + ". Relink it in CapCut (or plug the drive in) and run this again.")
    if not shutil.which("ffmpeg"):
        sys.exit("STOP: ffmpeg is missing. Install it, for example: brew install ffmpeg")
    py = whisper_python()
    if not py:
        sys.exit(NO_WHISPER)
    json.dump(dict(job=job, fixes=fixes), open(os.path.join(c, "words_job.json"), "w"))
    r = subprocess.run([py, os.path.join(HERE, "whisper_words.py"), os.path.join(c, "words_job.json"), os.path.join(c, "words.json")])
    if r.returncode: sys.exit("STOP: the transcription failed (see the lines above). Nothing in the project was changed.")
    w = json.load(open(os.path.join(c, "words.json")))
    print(len(w), "words ->", os.path.join(c, "words.json")); print(" ".join(x["text"] for x in w))


# ------------------------------------------------------------------ plan
def clean(t):
    t = t.strip()
    if re.fullmatch(r"[\d.,%$]+", re.sub(r"[^\w.,%$]", "", t)): return re.sub(r"[^\w.,%$]", "", t).rstrip(".,")
    return re.sub(r"[^\w'\-.]", "", t).strip(".")


BINDERS = {"a", "an", "the", "to", "of", "and", "or", "but", "in", "on", "at", "for", "with", "your", "my", "our", "this", "that", "is", "are", "you", "i", "it", "so", "if"}


def bad_break(a, b):
    """A line must not end on a little word that belongs to the next one."""
    return clean(a).lower() in BINDERS and not re.search(r"[.!?,]$", a)


def cmd_plan(p, mx):
    """A FIRST DRAFT. Claude must read it and fix it (see SKILL.md): it groups by pauses and punctuation, keeps lines <= mx,
    and marks short emphatic lines as one-liners. Word-by-word moments are Claude's call."""
    c = cache(p); W = need(p, "words.json", "words")
    d = load(p); _, top = find_presets(d)[0]; layout, sl = slots(d, top)
    nslot = len(sl)
    L = lambda ws: len(" ".join(clean(w["text"]) for w in ws))
    units, cur = [], []
    for w in W:
        if cur and (w["start"] - cur[-1]["end"] > 0.6 or L(cur + [w]) > 2 * mx + 1 or re.search(r"[.!?]$", cur[-1]["text"])):
            units.append(cur); cur = []
        cur.append(w)
    if cur: units.append(cur)
    caps = []
    def emit(u):
        ws = [clean(w["text"]) for w in u]
        if layout == "row":
            if len(u) > 1 and (len(u) > nslot or L(u) > mx):
                k = max(1, len(u) // 2); emit(u[:k]); emit(u[k:]); return
            caps.append(dict(start=u[0]["start"], end=u[-1]["end"], lines=[" ".join(ws)], kind="1")); return
        if L(u) <= mx or len(u) == 1:
            caps.append(dict(start=u[0]["start"], end=u[-1]["end"], lines=[" ".join(ws)], kind="1")); return
        best = None
        for i in range(1, len(u)):
            a, b = " ".join(ws[:i]), " ".join(ws[i:])
            over = max(0, len(a) - mx) + max(0, len(b) - mx)
            cost = over * 10 + (5 if bad_break(u[i - 1]["text"], u[i]["text"]) else 0) + abs(len(a) - len(b)) / 20
            if best is None or cost < best[0]: best = (cost, i, over)
        if best[2] or nslot < 2:
            k = best[1]; emit(u[:k]); emit(u[k:]); return
        caps.append(dict(start=u[0]["start"], end=u[-1]["end"], lines=[" ".join(ws[:best[1]]), " ".join(ws[best[1]:])], kind="2"))
    for u in units: emit(u)
    caps = [x for x in caps if any(l.strip() for l in x["lines"])]
    json.dump(caps, open(os.path.join(c, "caps.json"), "w"), indent=0, ensure_ascii=False)
    for x in caps: print(f"{x['start']:6.2f}-{x['end']:6.2f} [{x['kind']}] {' / '.join(x['lines'])}")
    print(len(caps), "captions ->", os.path.join(c, "caps.json"), "| layout", layout, "| now read it and make it engaging (SKILL.md)")


def cmd_check(p, mx):
    W = need(p, "words.json", "words"); caps = need(p, "caps.json", "plan")
    d = load(p); _, top = find_presets(d)[0]; layout, sl = slots(d, top)
    norm = lambda t: re.sub(r"[^\w]", "", t).lower()
    said = [norm(w["text"]) for w in W if norm(w["text"])]
    shown = [norm(t) for x in caps for l in x["lines"] for t in l.split() if norm(t)]
    errs = []
    for x in caps:
        for l in x["lines"]:
            if len(l) > mx and len(l.split()) > 1: errs.append(f"line over {mx}: {l!r} ({len(l)})")
        if layout == "lines" and len(x["lines"]) > len(sl): errs.append(f"more lines than the preset has slots: {x['lines']}")
        if layout == "row" and len(" ".join(x["lines"]).split()) > len(sl): errs.append(f"more words than the preset has slots: {x['lines']}")
        if x.get("kind") not in ("1", "2", "w"): errs.append(f"kind must be 1, 2 or w: {x}")
        if re.search(r"[!?,;:]|\.(?!\d)", " ".join(x["lines"])): errs.append(f"punctuation on a caption: {x['lines']}")
    for a, b in zip(caps, caps[1:]):
        if b["start"] < a["start"]: errs.append(f"out of order at {b['start']}")
    NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
    a = "".join(NUM.get(w, w) for w in said); b = "".join(NUM.get(w, w) for w in shown)     # letters only: "CapCut" == "Cap Cut"
    if a != b:
        k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        errs.append(f"the captions do not match what is said (a word dropped, doubled or changed) near: said '…{a[max(0,k-25):k+25]}…' shown '…{b[max(0,k-25):k+25]}…'")
    print("\n".join(errs) if errs else f"OK: {len(caps)} captions, lines <= {mx}, {len(shown)} words")
    if errs: sys.exit(1)


# ------------------------------------------------------------------ fonts and widths
def font_file(path):
    """(font file CapCut will really draw with, normalized x per em per size unit).
    CapCut draws a preset's font only if that file exists at the path the preset names (usually CapCut's own cache).
    When it is missing, CapCut falls back to its own system font en.ttf, which is a little wider. Both factors were
    measured on screen in CapCut."""
    if path and os.path.exists(path):
        return path, 0.00989
    for f in glob.glob("/Applications/CapCut*.app/Contents/Resources/Font/SystemFont/en.ttf"):
        return f, 0.01095
    return None, 0.01095


_FONTS = {}


def em_width(path):
    """A function text -> width in em units, read from the font file itself (its cmap and hmtx tables).
    None when the file cannot be read; the caller then estimates from the letter count."""
    if path in _FONTS:
        return _FONTS[path]
    fn = None
    try:
        b = open(path, "rb").read()
        u16 = lambda o: struct.unpack(">H", b[o:o + 2])[0]
        u32 = lambda o: struct.unpack(">I", b[o:o + 4])[0]
        base = u32(12) if b[:4] == b"ttcf" else 0                     # a font collection: take its first face
        tab = {b[base + 12 + i * 16:base + 16 + i * 16].decode("latin1"): u32(base + 20 + i * 16) for i in range(u16(base + 4))}
        upm, nh, hm, cm = u16(tab["head"] + 18), u16(tab["hhea"] + 34), tab["hmtx"], tab["cmap"]
        best = None
        for i in range(u16(cm + 2)):
            r = cm + 4 + i * 8
            pid, eid, sub = u16(r), u16(r + 2), cm + u32(r + 4)
            fmt = u16(sub)
            if (pid == 0 or (pid == 3 and eid in (1, 10))) and fmt in (4, 12) and (best is None or fmt > best[0]):
                best = (fmt, sub)
        fmt, sub = best
        if fmt == 4:
            n = u16(sub + 6) // 2
            e0 = sub + 14; s0 = e0 + 2 * n + 2; d0 = s0 + 2 * n; r0 = d0 + 2 * n
            def glyph(cp):
                for i in range(n):
                    if cp <= u16(e0 + 2 * i):
                        st = u16(s0 + 2 * i)
                        if cp < st: return 0
                        ro, dl = u16(r0 + 2 * i), u16(d0 + 2 * i)
                        if ro == 0: return (cp + dl) & 0xFFFF
                        g = u16(r0 + 2 * i + ro + 2 * (cp - st))
                        return (g + dl) & 0xFFFF if g else 0
                return 0
        else:
            groups = [struct.unpack(">III", b[sub + 16 + 12 * i:sub + 28 + 12 * i]) for i in range(u32(sub + 12))]
            def glyph(cp):
                for s, e, g in groups:
                    if s <= cp <= e: return g + cp - s
                return 0
        memo = {}
        def adv(ch):
            if ch not in memo:
                memo[ch] = u16(hm + 4 * min(glyph(ord(ch)), nh - 1)) / upm
            return memo[ch]
        fn = lambda text: sum(adv(ch) for ch in text)
        fn("Ag")
    except Exception:
        fn = None
    _FONTS[path] = fn
    return fn


_CAL = None


def text_width(text, s):
    """normalized width of one word as CapCut will draw it (row layout spacing)."""
    global _CAL
    if _CAL is None:
        try:
            _CAL = json.load(open(os.path.join(SKILL, "assets", "font_cal.json"), encoding="utf-8"))
        except Exception:
            _CAL = {}
    f, k = font_file(s["font"])
    w = em_width(f) if f else None
    em = w(text) if w else len(text) * 0.55
    cal = _CAL.get(os.path.basename(f or ""), 1.0)
    return (em + s["ls"] * (len(text) - 1)) * s["size"] * k * s["scale"] * cal


# ------------------------------------------------------------------ build
def preset_template(d, top):
    M = d["materials"]; D = {x["id"]: x for x in M["drafts"]}
    layout, sl = slots(d, top)
    root_id, tree = tree_of(d, top)
    own = set(top["extra_material_refs"]) | {top["material_id"]}
    mats = {k: [x for x in v if isinstance(x, dict) and x.get("id") in own] for k, v in M.items() if isinstance(v, list) and k != "drafts"}
    template = {"top": top, "mats": {k: v for k, v in mats.items() if v}, "drafts": [D[i] for i in tree]}
    defined = set()
    def col(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("id", "combination_id") and isinstance(v, str) and UU.fullmatch(v): defined.add(v)
                col(v)
        elif isinstance(o, list):
            for v in o: col(v)
    col(template)
    gap = 0.0
    if layout == "row" and len(sl) > 1:          # the preset's own spacing, evened out
        gs = [sl[i + 1]["x"] - sl[i]["x"] - (text_width(sl[i]["text"], sl[i]) + text_width(sl[i + 1]["text"], sl[i + 1])) / 2 for i in range(len(sl) - 1)]
        gap = max(0.02, sum(gs) / len(gs))
    return dict(top=top, layout=layout, sl=sl, root_id=root_id, tree=tree, own=own, defined=defined,
                tjson=json.dumps(template, ensure_ascii=False), gap=gap)


def cmd_build(p, write):
    d = load(p); M = d["materials"]
    found = find_presets(d)
    T = [preset_template(d, top) for _, top in found]
    caps = need(p, "caps.json", "plan")
    if not caps:
        sys.exit("STOP: the plan (caps.json) is empty, so there is nothing to build.")
    end_all = d["duration"] / US
    V_ = {v["id"]: v for v in M["videos"]}
    segs, new_mats, new_drafts = [], {}, []
    for ci, cp in enumerate(caps):
        pk = cp.get("preset", 0)
        if isinstance(pk, str):                                          # a preset can be named instead of numbered
            pk = next((i for i, tp_ in enumerate(T) if preset_name(V_, tp_["top"]) == pk), None)
        if pk is None or not (0 <= pk < len(T)):
            sys.exit(f"STOP: caption {ci} asks for preset {cp.get('preset')!r}, but the timeline has "
                     + ", ".join(f'{i} = "{preset_name(V_, tp_["top"])}"' for i, tp_ in enumerate(T)) + ". Fix caps.json.")
        tp = T[pk]
        layout, sl, nslot, root_id, gap = tp["layout"], tp["sl"], len(tp["sl"]), tp["root_id"], tp["gap"]
        m = {u: nid() for u in tp["defined"]}
        c = json.loads(UU.sub(lambda mm: m.get(mm.group(0), mm.group(0)), tp["tjson"]))
        drafts = {x["id"]: x for x in c["drafts"]}
        r = drafts[m[root_id]]["draft"]
        if layout == "lines":
            lines = cp["lines"]
            if cp.get("slots"):                                           # the plan names the lines to use (top first)
                use = [sl[i] for i in cp["slots"]]
            else:
                use = sl[len(sl) - len(lines):] if len(lines) < nslot else sl[:len(lines)]   # one line -> the last (accent) slot
            put = {m[mid]: ln for s, ln in zip(use, lines) for mid in s["mids"]}   # by each layer's own id (placeholders repeat)
        else:
            words = " ".join(cp["lines"]).split()
            use = sl[:len(words)]
            put = {m[mid]: wd for s, wd in zip(use, words) for mid in s["mids"]}
            ws = [text_width(w, s) for w, s in zip(words, use)]
            total = sum(ws) + gap * (len(ws) - 1); x = -total / 2; xs = []
            for w in ws: xs.append(x + w / 2); x += w + gap
            for s, xx in zip(use, xs):
                for rt in dict.fromkeys(s["root_tis"]):
                    seg = r["tracks"][rt]["segments"][0]
                    seg["clip"]["transform"]["x"] = xx - (s["x"] - seg["clip"]["transform"]["x"] * 1.0)
        used_rt = {rt for u in use for rt in u["root_tis"]}
        unused = {rt for s in sl if s not in use for rt in s["root_tis"] if rt not in used_rt}
        r["tracks"] = [t for i, t in enumerate(r["tracks"]) if i not in unused]
        for dr in drafts.values():
            for tm in dr["draft"]["materials"].get("texts", []):
                cc = json.loads(tm["content"])
                if tm["id"] in put:
                    new = put[tm["id"]]; cc["text"] = new
                    for st in cc["styles"]: st["range"] = [0, len(new)]
                    tm["content"] = json.dumps(cc, ensure_ascii=False, separators=(",", ":"))
        st = max(0.0, cp["start"] - 0.05)
        nxt = caps[ci + 1]["start"] - 0.05 if ci + 1 < len(caps) else end_all
        en = min(nxt if nxt - cp["end"] < 0.6 else cp["end"] + 0.35, end_all)
        st_us, du = int(round(st * 30) * FR), int(max(round((en - st) * 30), 8) * FR)
        for dr in drafts.values():
            for t in dr["draft"]["tracks"]:
                for s in t["segments"]:
                    for kf in s.get("common_keyframes", []):
                        # words fade in 0.20 s into the caption (the clip itself crossfades in first): 0.20 -> 0.30 s for the
                        # first line, 0.20 -> 0.33 s for a line that starts later
                        L_ = kf["keyframe_list"]
                        if t["type"] == "text" and kf["property_type"] == "KFTypeGlobalAlpha" and len(L_) == 2 and L_[0]["values"][0] < L_[1]["values"][0]:
                            L_[0]["time_offset"] = 200000
                            L_[1]["time_offset"] = 333334 if s["target_timerange"]["start"] > 0 else 300000
        for t in r["tracks"]:
            for s in t["segments"]:
                off = s["target_timerange"]["start"]
                s["target_timerange"]["duration"] = max(int(FR), du - off)
                s["source_timerange"] = {"start": (s.get("source_timerange") or {}).get("start", 0), "duration": s["target_timerange"]["duration"]}
        r["duration"] = max(r.get("duration", 0), du)
        for dr in drafts.values():
            tok = f"##_draftpath_placeholder_{nid()}_##/subdraft/{nid()}"
            dr["draft_file_path"], dr["draft_cover_path"], dr["draft_config_path"] = tok + "/draft_content.json", tok + "/draft_cover.jpg", tok + "/sub_draft_config.json"
        sg = c["top"]
        k0 = sg["clip"]["scale"]["x"]; kk = cp.get("scale", 1.25 if cp.get("kind") == "w" else 1.0)
        sg["clip"]["scale"] = {"x": k0 * kk, "y": k0 * kk}
        sg["target_timerange"] = {"start": st_us, "duration": du}
        sg["source_timerange"] = {"start": 0, "duration": du}
        for k, v in c["mats"].items():
            for x in v:
                if x["id"] == sg["material_id"]: x["duration"] = du
            new_mats.setdefault(k, []).extend(v)
        segs.append(sg); new_drafts.extend(drafts.values())
    tops = [tp["top"] for tp in T]
    drop = set()
    for tp in T: drop |= set(tp["tree"]) | tp["own"]
    for t in d["tracks"]:
        t["segments"] = [s for s in t["segments"] if not any(s is x for x in tops)]
    for k, v in M.items():
        if isinstance(v, list): M[k] = [x for x in v if not (isinstance(x, dict) and x.get("id") in drop)]
    for k, v in new_mats.items(): M.setdefault(k, []).extend(v)
    M["drafts"].extend(new_drafts)
    d["tracks"] = [t for i, t in enumerate(d["tracks"]) if i == 0 or t["segments"] or t["type"] != "video"]
    ri = max(s.get("render_index", 0) for t in d["tracks"] if t["type"] == "video" for s in t["segments"]) + 1
    for s in segs: s["render_index"] = ri
    last_video = max(i for i, t in enumerate(d["tracks"]) if t["type"] == "video")
    d["tracks"].insert(last_video + 1, {"attribute": 0, "flag": 2, "id": nid(), "is_default_name": False, "name": "captions", "segments": segs, "type": "video"})
    print(f"{len(segs)} captions built from {len(T)} preset(s); the preset clip itself is removed from the timeline")
    if write: save(p, d)
    else: print("(dry run: nothing written. Add --write to write it.)")


# ------------------------------------------------------------------ crossfade
def fade_assets():
    """CapCut's own Fade In / Fade Out animations, pointing at this Mac's effect cache. None when CapCut has not
    downloaded them yet (it downloads an animation the first time it is used)."""
    fades = json.load(open(os.path.join(SKILL, "assets", "fades.json"), encoding="utf-8"))
    out = []
    for name in ("Fade In", "Fade Out"):
        a, hit = fades[name], None
        for ud in user_data_dirs():
            g = [x for x in sorted(glob.glob(os.path.join(glob.escape(ud), "Cache", "effect", a["id"], "*"))) if os.path.isdir(x)]
            if g:
                hit = g[0]; break
        if not hit:
            return None
        out.append(dict(a, path=hit))
    return out


NO_FADES = ("STOP: CapCut has not downloaded its Fade In and Fade Out animations on this Mac yet, so the crossfade cannot be added. "
            "Nothing was written. In CapCut: select any clip, open Animation, click \"Fade In\" under In and \"Fade Out\" under Out once "
            "(you can undo it after), go back to the home screen and run this again. Or run it with --no-fade: the captions then "
            "switch with a hard cut.")


def word_fade(x, du):
    """Words fade in a beat after the caption arrives: 0.20 -> 0.30 s on the first line, 0.20 -> 0.33 s on a line that
    starts later. On a short caption (a word-by-word word) the same shape is scaled down so the word is fully visible
    by a third of the caption's time."""
    later = x["target_timerange"]["start"] > 0
    delay = min(200000, int(0.22 * du)); ln = min(133334 if later else 100000, int(0.12 * du))
    for kf in x.get("common_keyframes", []):
        L_ = kf["keyframe_list"]
        if kf["property_type"] == "KFTypeGlobalAlpha" and len(L_) == 2 and L_[0]["values"][0] < L_[1]["values"][0]:
            L_[0]["time_offset"], L_[1]["time_offset"] = delay, delay + max(1, ln)


def cmd_xfade(p, write, fade=True):
    d = load(p); M = d["materials"]; D = {x["id"]: x for x in M["drafts"]}
    MA = {x["id"]: x for x in M.get("material_animations", [])}
    fin = fout = None
    if fade:
        fa = fade_assets()
        if not fa: sys.exit(NO_FADES)
        fin, fout = fa
    over = OVER if fade else 0
    cap_tracks = [t for t in d["tracks"] if t["type"] == "video" and (t.get("name") or "").startswith("captions")]
    if not cap_tracks: sys.exit("STOP: no captions on the timeline yet; run `ppc.py build <project> --write` first.")
    segs = sorted([s for t in cap_tracks for s in t["segments"]], key=lambda s: s["target_timerange"]["start"])
    caps = need(p, "caps.json", "plan")
    if len(segs) != len(caps): sys.exit(f"STOP: {len(segs)} caption clips but {len(caps)} captions in the plan; run build first")
    fr = lambda t: int(round(t * 30)); end_f = int(d["duration"] // FR)
    for i, (s, c) in enumerate(zip(segs, caps)):
        a = max(0, fr(c["start"]) - LEAD)
        if i + 1 < len(caps):
            nxt = max(0, fr(caps[i + 1]["start"]) - LEAD)
            b = nxt + over if caps[i + 1]["start"] - c["end"] <= LONG else fr(c["end"] + TAIL)
        else:
            b = end_f
        b = max(b, a + 6)
        du = int((b - a) * FR)
        s["target_timerange"] = {"start": int(a * FR), "duration": du}
        s["source_timerange"] = {"start": 0, "duration": du}
        root_d = D[next(r for r in s["extra_material_refs"] if r in D)]["draft"]
        root_d["duration"] = max(root_d.get("duration", 0), du)
        for t in root_d["tracks"]:
            for x in t["segments"]:
                off = x["target_timerange"]["start"]
                x["target_timerange"]["duration"] = max(int(FR), du - off)
                x["source_timerange"] = {"start": (x.get("source_timerange") or {}).get("start", 0), "duration": x["target_timerange"]["duration"]}
                if t["type"] == "text":
                    word_fade(x, du)
        for mm in M["videos"]:
            if mm["id"] == s["material_id"]: mm["duration"] = du
        if fade:
            anims = [dict(copy.deepcopy(fin), start=0, duration=int(FADE * FR)), dict(copy.deepcopy(fout), start=du - int(FADE * FR), duration=int(FADE * FR))]
            mid = next((r for r in s["extra_material_refs"] if r in MA), None)
            if mid: MA[mid]["animations"] = anims
            else:
                m = {"id": nid(), "type": "sticker_animation", "animations": anims, "multi_language_current": "none"}
                M.setdefault("material_animations", []).append(m); MA[m["id"]] = m; s["extra_material_refs"].append(m["id"])
    base = {k: v for k, v in cap_tracks[0].items() if k != "segments"}
    ri = max(s.get("render_index", 0) for s in segs)
    A = dict(copy.deepcopy(base), id=nid(), name="captions A", segments=segs[0::2])
    B = dict(copy.deepcopy(base), id=nid(), name="captions B", segments=segs[1::2])
    for s in A["segments"]: s["render_index"] = ri
    for s in B["segments"]: s["render_index"] = ri + 1
    pos = d["tracks"].index(cap_tracks[0])
    d["tracks"] = [t for t in d["tracks"] if t not in cap_tracks]
    d["tracks"][pos:pos] = [A, B]
    for tr in (A, B):
        for x, y in zip(tr["segments"], tr["segments"][1:]):
            if x["target_timerange"]["start"] + x["target_timerange"]["duration"] > y["target_timerange"]["start"]:
                sys.exit(f"STOP: two captions would overlap on one track near {y['target_timerange']['start'] / US:.2f} s "
                         "(captions too close together). Merge or retime them in caps.json, then build and xfade again. Nothing was written.")
    print(f"crossfade: {len(segs)} captions on 2 tracks ({len(A['segments'])}/{len(B['segments'])}), lead {LEAD}f, "
          + (f"fade {FADE}f, overlap {over}f" if fade else "no fade, hard cuts"))
    if write: save(p, d)
    else: print("(dry run: nothing written. Add --write to write it.)")


# ------------------------------------------------------------------ safe self-check
def cmd_selfcheck():
    """Checks this Mac for what auto-caption needs. Opens no project, changes nothing, never touches CapCut."""
    bad = []
    def line(ok, what, fix=""):
        print(("OK       " if ok else "MISSING  ") + what + ("" if ok or not fix else "\n         -> " + fix))
        if not ok: bad.append(what)
    line(platform.system() == "Darwin" and platform.machine() == "arm64", "a Mac with Apple Silicon", "the speech model only runs on a Mac with an M1 chip or newer")
    line(shutil.which("ffmpeg") is not None, "ffmpeg", "install it, for example: brew install ffmpeg")
    r = root(stop=False)
    line(bool(r), "CapCut projects folder" + (f" ({r})" if r else ""), "open CapCut once and make a project; if your projects are somewhere else, set CAPCUT_DRAFTS")
    if r:
        print(f"         {len(glob.glob(os.path.join(glob.escape(r), '*', 'draft_meta_info.json')))} projects found (not opened)")
    P = library_presets()
    line(bool(P), "saved presets in CapCut (\"My presets\")" + (f": {len(P)} in {library()}" if P else ""),
         "save your caption as a preset in CapCut first; its name under \"My presets\" is the name you type")
    if P:
        print("         newest: " + ", ".join(f'"{x[0]}"' for x in P[:5]))
    py = whisper_python()
    line(bool(py), "speech model environment" + (f" ({py})" if py else ""), "install the reel-cut skill from this pack first: auto-caption uses its Python environment (~/.capcut-skills/venv); say: set up my CapCut skills")
    if py:
        ok = subprocess.run([py, "-c", "import mlx_whisper, numpy"], capture_output=True).returncode == 0
        line(ok, "mlx-whisper and numpy import there", "~/.capcut-skills/venv/bin/pip install mlx-whisper numpy")
    line(fade_assets() is not None, "CapCut's Fade In and Fade Out animations are downloaded",
         "in CapCut select any clip, open Animation and click \"Fade In\" and \"Fade Out\" once; or build with xfade --no-fade")
    try:
        os.makedirs(DATA, exist_ok=True); ok = os.access(DATA, os.W_OK)
    except Exception:
        ok = False
    line(ok, f"can write backups and plans ({DATA})", "check the permissions of the skill folder")
    print()
    if bad:
        print(f"{len(bad)} thing(s) to fix, see the lines marked MISSING. CapCut was not touched.")
        sys.exit(1)
    print("Self-check passed. CapCut was not touched and no project was opened.")
    print("Not checked here: that your preset is a caption (text) design, and how the captions look in CapCut. Check those on a copy of a project.")


def is_open(p):
    return os.path.exists(os.path.join(p, ".locked")) and capcut_started() is not None


def through_reload(p, argv):
    """The project is open in CapCut: close it, run this same command, reopen it (reel-cut's reload, the screen
    freezes for a moment). Returns False when the reload tool is not installed, so the caller stops as before."""
    tool = os.path.normpath(os.path.join(SKILL, "..", "reel-cut", "tool", "instant_edit.py"))
    home = os.path.expanduser(os.environ.get("CAPCUT_SKILLS_HOME", "~/.capcut-skills"))
    if os.environ.get("CAPCUT_IN_RELOAD") or not os.path.isfile(tool) or \
            not all(os.path.isfile(os.path.join(home, "bin", h)) for h in ("click", "curtain")):
        return False
    try:
        name = json.load(open(os.path.join(p, "draft_meta_info.json"), encoding="utf-8")).get("draft_name") or os.path.basename(p)
    except (OSError, ValueError):
        name = os.path.basename(p)
    py = os.path.join(home, "venv", "bin", "python")
    py = py if os.path.isfile(py) else sys.executable
    print(f"(the project is open in CapCut: closing it, writing, reopening it)")
    r = subprocess.run([py, tool, p, name, "--then", sys.executable, os.path.abspath(__file__), argv[0], name] + argv[2:])
    if r.returncode == 3:
        sys.exit(1)                                   # the write itself stopped; its message is above
    if r.returncode:
        sys.exit(f"STOP: the automatic reload did not finish (see above). If CapCut is on its home screen, run the same "
                 f"command again; if it keeps failing, go to CapCut's home screen yourself (CapCut menu > Back to home "
                 f"page), run it again, then double-click the project to reopen it.")
    sys.exit(0)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help", "help"):
        sys.exit(__doc__)
    if a[0] == "selfcheck":
        cmd_selfcheck(); sys.exit()
    if a[0] in ("find", "presets"):
        q = " ".join(x for x in a[1:] if x != "--all")
        (cmd_find if a[0] == "find" else cmd_presets)(q, "--all" in a); sys.exit()
    if a[0] not in ("add", "inspect", "words", "plan", "check", "build", "xfade", "save"):
        sys.exit(__doc__)
    if len(a) < 2:
        sys.exit(f"STOP: `{a[0]}` needs a project: ppc.py {a[0]} \"<project name>\"  (or `open` for the project open in CapCut). `ppc.py find` lists yours.")
    cmd, p = a[0], proj(a[1])
    writes = cmd in ("add", "save") or (cmd in ("build", "xfade") and "--write" in a)
    if ((cmd == "build" and "--xfade" in a) or cmd == "xfade") and "--write" in a and "--no-fade" not in a \
            and not fade_assets():
        print("Note: CapCut has not downloaded its Fade In and Fade Out animations on this Mac yet, so the captions "
              "change with hard cuts this time. For the soft crossfade: in CapCut select any clip, open Animation, click "
              "Fade In and Fade Out once, then run the crossfade again.")
        a.append("--no-fade")                         # before the reload, so the run inside it gets it too
    if writes and is_open(p):
        through_reload(p, a)
    if cmd == "save":
        print("Saved: the project file is up to date."); sys.exit()
    rest, opt, i = [], {}, 2
    while i < len(a):                                                    # options with a value: --max 16, --y -0.40
        if a[i] in ("--max", "--y") and i + 1 < len(a):
            opt[a[i]] = a[i + 1]; i += 2
        else:
            rest.append(a[i]); i += 1
    try:
        mx, y = int(opt.get("--max", 16)), float(opt.get("--y", -0.40))
    except ValueError:
        sys.exit("STOP: --max takes a whole number (for example --max 16) and --y a number (for example --y -0.40).")
    flags = {x for x in rest if x.startswith("--")}
    words = [x for x in rest if not x.startswith("--")]
    if cmd == "add": cmd_add(p, words, y)
    elif cmd == "inspect": cmd_inspect(p)
    elif cmd == "words": cmd_words(p, [x for x in words if "=" in x])
    elif cmd == "plan": cmd_plan(p, mx)
    elif cmd == "check": cmd_check(p, mx)
    elif cmd == "build":
        cmd_build(p, "--write" in flags)
        if "--xfade" in flags:
            cmd_xfade(p, "--write" in flags, "--no-fade" not in flags)
    elif cmd == "xfade": cmd_xfade(p, "--write" in flags, "--no-fade" not in flags)
