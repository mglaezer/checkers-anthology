"""Replay each printed answer on the recognised position.
Usage: verify.py WORKDIR -> WORKDIR/verify.json"""
import sys, json, itertools, re
from multiprocessing import Pool
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import engine_v1 as engine
work = sys.argv[1]
B = json.load(open(work + "/boards.json")); A = json.load(open(work + "/answers.json"))

def simple(f):
    pos = {}
    for s, v in f.items():
        if v[0] > 0.88: pos[s] = "b"
        elif v[1] > 0.1 or v[3] - v[2] > 0.33: pos[s] = "w"
    return pos

import solve, fuzzy
def check(pos, moves):
    r = solve.replay(pos, moves); r["pos"] = pos
    if r["ok"]: r["proven"] = solve.proven(pos, r["line"], r["side"])
    return r

import os
import numpy as np
SQ = [c + str(r) for r in range(8, 0, -1) for c in "abcdefgh" if ("abcdefgh".index(c) + r) % 2 == 1]
CLS = ["", "w", "b", "W", "B"]
PR = np.load(work + "/probs.npy") if os.path.exists(work + "/probs.npy") and "--bootstrap" not in sys.argv else None

# squares a reviewer read differently from the scan, and the boards a reviewer compared with the scan
OV = json.load(open(work + "/overrides.json")) if os.path.exists(work + "/overrides.json") else {"pos": {}, "seen": []}
SEEN = set(OV["seen"])
REOCR = json.load(open(work + "/reocr.json")) if os.path.exists(work + "/reocr.json") else {}
# what rescan.py read in a second, sharper scan for the problems that did not replay
RESCAN = json.load(open(work + "/rescan.json")) if os.path.exists(work + "/rescan.json") else {}
# main lines a reviewer read from the scan where no OCR reading replays, with the book's misprints corrected so that the line is legal
FIX = json.load(open(work + "/answers_fix.json")) if os.path.exists(work + "/answers_fix.json") else {}

def reviewed(n, pos):
    for s, c in (OV["pos"].get(str(n)) or {}).items():
        if c: pos[s] = c
        else: pos.pop(s, None)
    return pos

def lenient(i, b, texts):
    """The strict replay gave up: let the engine pick, ply by ply, the legal move nearest to the print (fuzzy.py)."""
    # a reading that lost its last printed line would pass as a whole answer; the longest numbering among the readings says how many moves there are
    need = max(fuzzy.numbered(t) for t in texts)
    pos = reviewed(b["n"], {s: CLS[c] for s, c in zip(SQ, PR[i].argmax(axis=1)) if c})
    for t in texts:
        f = fuzzy.replay(pos, t)
        if f and (len(f["line"]) + 1) // 2 >= need:
            return {"ok": True, "line": f["line"], "at": len(f["line"]), "of": len(f["line"]), "why": "", "side": "w", "guessed": 0, "skipped": 0, "pos": pos,
                    "proven": solve.proven(pos, f["line"], "w"), "seen": b["n"] in SEEN, "conf": round(float(PR[i].max(axis=1).min()), 3), "fuzzy": f["cost"]}

def learned(i, b, moves):
    p = PR[i]; best_c = p.argmax(axis=1)
    pos = {s: CLS[c] for s, c in zip(SQ, best_c) if c}
    fix = OV["pos"].get(str(b["n"]))
    if fix:
        for s, c in fix.items():
            if c: pos[s] = c
            else: pos.pop(s, None)
    r = check(pos, moves)
    r["seen"] = b["n"] in SEEN
    if fix: r["fixed"] = sorted(fix)
    if not r["ok"] and not r["seen"]:
        # a failed replay means a misread square; give the least certain squares their second choice, one or two at a time
        unsure = [j for j in np.argsort(p.max(axis=1)) if p[j].max() < 0.97][:7]
        alts = [(SQ[j], CLS[int(np.argsort(p[j])[-2])]) for j in unsure]
        best = r
        for k in (1, 2):
            for ch in itertools.combinations(alts, k):
                q = dict(pos)
                for s, c in ch:
                    if c: q[s] = c
                    else: q.pop(s, None)
                t = check(q, moves)
                if t["ok"] or t["at"] > best["at"]: best = t; best["repaired"] = [s + "=" + (c or "-") for s, c in ch]
                if best["ok"]: break
            if best["ok"]: break
        r = best; r["seen"] = False
    r["conf"] = round(float(p.max(axis=1).min()), 3)
    return r

def one(ib):
    i, b = ib
    text = FIX.get(str(b["n"])) or A.get(str(b["n"]), {}).get("text", "")
    moves = solve.parse(text)
    if PR is not None:
        r = learned(i, b, moves)
        again = ([REOCR[str(b["n"])]] if str(b["n"]) in REOCR else []) + RESCAN.get(str(b["n"]), {}).get("texts", [])
        for t2 in again:      # other OCR readings of the same printed answer
            if r["ok"]: break
            t = learned(i, b, solve.parse(t2))
            if t["ok"]: r = t; r["reocr"] = True
        pos2 = RESCAN.get(str(b["n"]), {}).get("pos")
        for t2 in [text] + again if pos2 else []:      # the diagram as the second scan shows it
            if r["ok"]: break
            t = check(reviewed(b["n"], dict(pos2)), solve.parse(t2))
            if t["ok"]: r = t; r["seen"] = b["n"] in SEEN; r["conf"] = 0; r["rescan"] = True
        if not r["ok"]:
            t = lenient(i, b, [text] + again)
            if t: r = t
        r["n"] = b["n"]; return r
    pos = simple(b["feats"])
    r = check(pos, moves)
    if not r["ok"]:
        # a failed replay means a misread square; drop weak whites (no closed outline) one or two at a time and replay again
        weak = [s for s, p in pos.items() if p == "w" and b["feats"][s][1] <= 0.1]
        best = r
        for k in (1, 2):
            for drop in itertools.combinations(weak, k):
                t = check({s: p for s, p in pos.items() if s not in drop}, moves)
                if t["ok"] or t["at"] > best["at"]: best = t; best["repaired"] = list(drop)
                if best["ok"]: break
            if best["ok"]: break
        r = best
    r["n"] = b["n"]
    return r

if __name__ == "__main__":
    with Pool(8) as p: R = p.map(one, list(enumerate(B)), chunksize=20)
    json.dump(R, open(work + "/verify.json", "w"))
    full = [r for r in R if r["ok"]]
    print("boards", len(R), "full", len(full), "prefix>=4", sum(1 for r in R if not r["ok"] and r["at"] >= 4), "prefix 1-3", sum(1 for r in R if not r["ok"] and 0 < r["at"] < 4), "none", sum(1 for r in R if r["at"] == 0))
    print("repaired", sum(1 for r in R if r.get("repaired")), "black to move", sum(1 for r in R if r["side"] == "b" and r["at"] > 0), "with guessed moves", sum(1 for r in R if r["ok"] and r["guessed"]), "with skipped variations", sum(1 for r in R if r["ok"] and r["skipped"]))
    print("no moves parsed", [r["n"] for r in R if r["of"] == 0][:50])
    for lo in range(0, 2750, 50):
        seg = [r for r in R if lo < r["n"] <= lo + 50]
        print(lo + 1, "full", sum(1 for r in seg if r["ok"]), "p4", sum(1 for r in seg if not r["ok"] and r["at"] >= 4), "p1-3", sum(1 for r in seg if not r["ok"] and 0 < r["at"] < 4), "none", sum(1 for r in seg if r["at"] == 0), end=" | ")
