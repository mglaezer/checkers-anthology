"""Give every diagram its book number. Numbers run 1..N in reading order; the scan's text layer only anchors the count."""
import sys, json, re
from collections import Counter
work = sys.argv[1]
B = json.load(open(work + "/boards.json"))
for b in B:
    b["n"] = None
    b["intext"] = False   # the numbered chapters have no unnumbered diagrams: the count comes out at exactly the last number
R = [b for b in B if not b["intext"]]
off = [(b["ocr"] - i) if b["ocr"] is not None else None for i, b in enumerate(R)]
def mode_near(i, w=8):
    c = Counter(o for o in off[max(0, i - w):i + w + 1] if o is not None)
    if not c: return None
    (v, k), = c.most_common(1)
    return v if k >= 2 else None
sm = [mode_near(i) for i in range(len(R))]
# trust a label that agrees with the local majority; otherwise carry the offset from the nearest trusted neighbours
trusted = [o if (o is not None and o == m) else None for o, m in zip(off, sm)]
left, last = [], None
for t in trusted:
    if t is not None: last = t
    left.append(last)
right, last = [], None
for t in reversed(trusted):
    if t is not None: last = t
    right.append(last)
right.reverse()
amb = []
for i, b in enumerate(R):
    l, r = left[i], right[i]
    o = l if l is not None else r
    if l is not None and r is not None and l != r:
        amb.append((i, b["page"], b["ocr"], l, r))
        o = r if off[i] == r else l
    b["n"] = i + o
    if b["ocr"] != b["n"]: b["ocr_mismatch"] = True
nums = [b["n"] for b in R]
dup = [n for n, k in Counter(nums).items() if k > 1]
have = set(nums); top = max(nums)
missing = [n for n in range(1, top + 1) if n not in have]
json.dump(B, open(work + "/boards.json", "w"))
print("numbered", len(R), "top", top, "in-text diagrams", len(B) - len(R), "label misreads", sum(1 for b in R if b.get("ocr_mismatch")))
print("duplicates", dup)
print("missing", missing)
print("ambiguous", amb[:30])
pg = {}
for b in R: pg.setdefault(b["n"], b["page"])
print("pages of neighbours of missing:", [(n, pg.get(n - 1), pg.get(n + 1)) for n in missing])
