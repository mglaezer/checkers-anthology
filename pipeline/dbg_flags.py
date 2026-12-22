
import sys, json
import numpy as np
work = sys.argv[1]
B = json.load(open(work + "/boards.json")); V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}
PR = np.load(work + "/probs.npy")
SQ = [c + str(r) for r in range(8, 0, -1) for c in "abcdefgh" if ("abcdefgh".index(c) + r) % 2 == 1]
rank, low, mat, cnt = [], [], [], []
for i, b in enumerate(B):
    v = V[b["n"]]; pos = v["pos"]
    if any((c == "w" and s[1] == "8") or (c == "b" and s[1] == "1") for s, c in pos.items()): rank.append(b["n"])
    unproven_low = [SQ[j] for j in range(32) if PR[i, j].max() < 0.9 and SQ[j] not in v.get("proven", {})]
    if unproven_low: low.append(b["n"])
    w = sum(1 for c in pos.values() if c.lower() == "w"); k = sum(1 for c in pos.values() if c.lower() == "b")
    if abs(w - k) > 2: mat.append((b["n"], w, k))
    if w > 12 or k > 12 or w == 0 or k == 0: cnt.append((b["n"], w, k))
print("man on its last rank", len(rank), rank[:60])
print("unproven square below 0.9", len(low))
print("material differs by more than 2:", len(mat), mat[:40])
print("impossible counts", cnt)
for n in (7, 689, 796, 2206, 1848):
    print(n, {s: c for s, c in V[n]["pos"].items() if s in ("b8", "a7", "d8", "f8", "h8", "f6", "h6")})
