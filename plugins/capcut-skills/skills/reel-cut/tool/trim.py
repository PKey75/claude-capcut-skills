#!/usr/bin/env python3
"""Rule-exact trimming + join check (the rules in plain words: CUT_RULES.md).

  python3 trim.py refine <wav16k> rough_keeps.json out_keeps.json   rough phrase ranges -> exact pieces
  python3 trim.py check  <wav16k> keeps.json                         check every piece/join, exit 1 on a problem

Rules: speech thr = p95 - 17 dB; floor thr = floor + 35% of (p95 - floor).
 start = first frame above speech thr (minus 1 frame if the onset is soft, i.e. the 10 ms before it are above floor thr)
 end   = last frame above FLOOR thr after the last loud frame (the word's full decay), +0 frames
 pause = gap between speech blocks >= 4 frames -> split there; shorter gaps stay
 pieces < 4 frames are dropped
"""
import json, sys, wave
import numpy as np

FPS = 30


def loud(wav):
    w = wave.open(wav); sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    hop = int(sr * 0.01); n = len(a) // hop
    db = 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))
    pk, fl = np.percentile(db, 95), np.percentile(db, 10)
    return db, pk - 17, fl + 0.35 * (pk - fl)


def blocks(db, sp, i0, i1, min_gap_cs):
    on = db[i0:i1] > sp
    runs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]: j += 1
            runs.append([i0 + i, i0 + j]); i = j
        else:
            i += 1
    out = []
    for r in runs:
        if out and r[0] - out[-1][1] < min_gap_cs: out[-1][1] = r[1]
        else: out.append(list(r))
    return [b for b in out if b[1] - b[0] >= 6]   # drop clicks < 60 ms


def refine(wav, rough):
    """v1. A v2 that walked starts back / ends forward ended 3-7 frames EARLIER than the hand cuts it was measured
    against (a hand cut lands after the fade is fully gone, -45..-59 dB), so it was reverted."""
    db, sp, fl = loud(wav)
    gap_cs = int(round(4 / FPS * 100))           # 4 frames = 13 cs
    pieces = []
    for s, e in rough:
        i0, i1 = int(s * 100), int(e * 100)
        for b0, b1 in blocks(db, sp, i0, i1, gap_cs):
            st = b0 - (1 if db[max(b0 - 1, 0)] > fl else 0) * 3   # soft onset: ~1 frame lead
            en = b1
            while en < min(i1 + 30, len(db)) and fl < db[en] <= sp: en += 1   # follow the decay, never into the next loud word
            fs, fe = int(np.floor(st / 100 * FPS)), int(np.ceil(en / 100 * FPS))
            if pieces and fs <= pieces[-1][1]: pieces[-1][1] = max(pieces[-1][1], fe)
            else: pieces.append([fs, fe])
    pieces = [p for p in pieces if p[1] - p[0] >= 4]
    # Learned from hand fixes: (1) a SPLICE end (the speech carries on past the rough end, i.e. the next word of a
    # dropped take follows with no pause) landed inside the last word (-15..-19 dB); the hand fix was 6-9 frames later,
    # at about -36..-39 dB. So: walk a splice end forward until the level is <= speech thr - 6 dB (max 10 frames).
    # (2) the LAST piece of the reel rings out: walk forward until <= floor thr - 10 dB (max 8 frames).
    for k, (fs, fe) in enumerate(pieces):
        i = int(fe / FPS * 100)
        if i < len(db) and db[i - 1] > sp - 6:
            lim = i + int(10 / FPS * 100)
            while i < min(lim, len(db) - 1) and db[i] > sp - 6: i += 1
            pieces[k][1] = int(np.ceil(i / 100 * FPS))
    if pieces:
        i = int(pieces[-1][1] / FPS * 100); lim = i + int(8 / FPS * 100)
        while i < min(lim, len(db) - 1) and db[i] > fl - 10: i += 1
        pieces[-1][1] = int(np.ceil(i / 100 * FPS))
    return [[round(a / FPS, 4), round(b / FPS, 4)] for a, b in pieces]


def check(wav, keeps):
    db, sp, fl = loud(wav)
    bad = []
    for k, (s, e) in enumerate(keeps, 1):
        i0, i1 = int(round(s * 100)), int(round(e * 100))
        seg = db[i0:i1]
        L = np.where(seg > sp)[0]
        if (e - s) * FPS < 4: bad.append(f"piece {k}: only {(e-s)*FPS:.0f} frames")
        if not len(L): bad.append(f"piece {k}: no speech"); continue
        lead = L[0] / 100 * FPS
        if lead > 1.5: bad.append(f"piece {k}: {lead:.1f} frames of quiet before the first sound")
        tail_f = np.where(seg > fl)[0][-1]
        if (len(seg) - 1 - tail_f) / 100 * FPS > 1.5: bad.append(f"piece {k}: {(len(seg)-1-tail_f)/100*FPS:.1f} frames of silence after the word")
        if i1 < len(db) and db[i1] > sp: bad.append(f"piece {k}: ends while still loud (word clipped?)")
        on = seg > sp; run = 0; first = L[0]
        for x in on[first:L[-1]]:
            run = run + 1 if not x else 0
            if run == 13: bad.append(f"piece {k}: a pause of 4+ frames inside"); break
    return bad


if __name__ == "__main__":
    cmd, wav = sys.argv[1], sys.argv[2]
    ks = [k[:2] for k in json.load(open(sys.argv[3]))]
    if cmd == "refine":
        out = refine(wav, ks); json.dump(out, open(sys.argv[4], "w"))
        print(f"{len(ks)} rough -> {len(out)} pieces, {sum(b-a for a,b in out):.2f}s")
    else:
        b = check(wav, ks)
        print("all joins clean" if not b else "\n".join(b)); sys.exit(1 if b else 0)
