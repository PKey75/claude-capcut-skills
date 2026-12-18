#!/usr/bin/env python3
"""J-cuts, file route. Builds: video track = pieces with the picture ending n frames early; audio extracted
(video material has_sound_separated/extra_type_option like CapCut's Extract audio) onto TWO audio tracks in a
checkerboard; each audio piece keeps its full length and starts with its picture. n per join = the outgoing piece's
quiet tail after its last loud frame, clamped 1..4.
Structure (audio material/segment fields) is cloned from templates/jcut_audio_template.json.

python3 jcuts.py overlaps <wav16k> keeps.json            -> prints the overlap frames per join
(library) apply_jcuts(draft_dict, keeps, overlaps, fps)   -> used by fast_edit.py --jcuts
"""
import copy, json, os, sys, uuid
import numpy as np, wave

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "templates", "jcut_audio_template.json")
US = 1_000_000


def nid():
    return str(uuid.uuid4()).upper()


def loudness(wav):
    w = wave.open(wav); sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    hop = int(sr * 0.01); n = len(a) // hop
    return 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))


def overlaps(wav, keeps, fps=30):
    db = loudness(wav); sp = np.percentile(db, 95) - 17
    out = []
    for s, e in keeps[:-1]:
        seg = db[int(s * 100):int(e * 100)]
        loud = np.where(seg > sp)[0]
        tail = (len(seg) - 1 - loud[-1]) / 100 * fps if len(loud) else 1
        out.append(int(min(4, max(1, round(tail)))))
    return out


def _clone_refs(dst, src_doc, refs):
    out = []
    for ref in refs:
        for kind, lst in src_doc["materials"].items():
            if isinstance(lst, list):
                hit = next((m for m in lst if isinstance(m, dict) and m.get("id") == ref), None)
                if hit:
                    cl = copy.deepcopy(hit); cl["id"] = nid()
                    dst["materials"].setdefault(kind, []).append(cl); out.append(cl["id"]); break
    return out


def apply_jcuts(d, keeps, ovl, fps=30):
    ref = json.load(open(REF, encoding="utf-8"))
    r_aseg = next(t for t in ref["tracks"] if t["type"] == "audio")["segments"][0]
    r_amat = next(m for m in ref["materials"]["audios"] if m["id"] == r_aseg["material_id"])
    vt = next(t for t in d["tracks"] if t["type"] == "video")
    tmpl = max(vt["segments"], key=lambda s: s["source_timerange"]["duration"])
    vmat = next(m for m in d["materials"]["videos"] if m["id"] == tmpl["material_id"])
    vmat["has_sound_separated"] = True; vmat["extra_type_option"] = 1
    fr = lambda s: int(round(s * fps))
    vsegs, atr = [], [[], []]
    pos = 0  # frames on the timeline
    for i, (s, e) in enumerate(keeps):
        s_f, e_f = fr(s), fr(e)
        n = ovl[i] if i < len(ovl) else 0
        pic = e_f - s_f - n
        v = copy.deepcopy(tmpl); v["id"] = nid()
        v["source_timerange"] = {"start": int(s_f * US / fps), "duration": int(pic * US / fps)}
        v["target_timerange"] = {"start": int(pos * US / fps), "duration": int(pic * US / fps)}
        v["extra_material_refs"] = _clone_refs(d, d, tmpl.get("extra_material_refs", []))
        vsegs.append(v)
        am = copy.deepcopy(r_amat); am["id"] = nid(); am["path"] = vmat["path"]
        am["name"] = os.path.splitext(os.path.basename(vmat["path"]))[0]; am["duration"] = vmat.get("duration", am["duration"])
        am["local_material_id"] = vmat.get("local_material_id", "")
        d["materials"].setdefault("audios", []).append(am)
        a = copy.deepcopy(r_aseg); a["id"] = nid(); a["material_id"] = am["id"]
        a["source_timerange"] = {"start": int(s_f * US / fps), "duration": int((e_f - s_f) * US / fps)}
        a["target_timerange"] = {"start": int(pos * US / fps), "duration": int((e_f - s_f) * US / fps)}
        a["extra_material_refs"] = _clone_refs(d, ref, r_aseg.get("extra_material_refs", []))
        atr[i % 2].append(a)
        pos += pic
    vt["segments"] = vsegs
    d["tracks"] = [t for t in d["tracks"] if t["type"] != "audio" or t.get("_keep")]
    for segs in atr:
        d["tracks"].append({"attribute": 0, "flag": 0, "id": nid(), "is_default_name": True, "name": "", "segments": segs, "type": "audio"})
    last = vsegs[-1]["target_timerange"]; d["duration"] = last["start"] + last["duration"]
    return d["duration"]


if __name__ == "__main__" and sys.argv[1:2] == ["overlaps"]:
    k = json.load(open(sys.argv[3])); print(overlaps(sys.argv[2], [x[:2] for x in k]))
