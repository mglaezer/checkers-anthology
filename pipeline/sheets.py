"""Review sheets for a second, visual check: scan beside the recognised position; label strips; first lines of answers.
Usage: sheets.py WORKDIR -> WORKDIR/review/*.png + review/index.json"""
import sys, json, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont
work = sys.argv[1]; out = work + "/review"; os.makedirs(out, exist_ok=True)
for f in os.listdir(out):
    if f.endswith(".png"): os.remove(out + "/" + f)
B = json.load(open(work + "/boards.json")); V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}
A = {int(k): v for k, v in json.load(open(work + "/answers.json")).items()}
PR = np.load(work + "/probs.npy")
SQ = [c + str(r) for r in range(8, 0, -1) for c in "abcdefgh" if ("abcdefgh".index(c) + r) % 2 == 1]
font = lambda s: ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", s)
random.seed(1)
pages = {}
def page(k, rot=False):
    if (k, rot) not in pages:
        if len(pages) > 6: pages.clear()
        g = Image.open("%s/pages/p-%03d.png" % (work, k)).convert("L")
        pages[(k, rot)] = Image.fromarray(np.rot90(np.asarray(g)).copy()) if rot else g
    return pages[(k, rot)]

def draw_pos(pos, size=400):
    m = 28; s = (size - m) // 8; im = Image.new("L", (size, size), 255); d = ImageDraw.Draw(im)
    for r in range(8):
        for c in range(8):
            rank = 8 - r; q = "abcdefgh"[c] + str(rank); x, y = m + c * s, r * s
            if (c + rank) % 2 == 1: d.rectangle([x, y, x + s, y + s], fill=205)
            p = pos.get(q)
            if p:
                d.ellipse([x + 6, y + 6, x + s - 6, y + s - 6], fill=255 if p.lower() == "w" else 0, outline=0, width=3)
                if p.isupper(): d.text((x + s / 2, y + s / 2), "K", font=font(22), fill=0 if p == "W" else 255, anchor="mm")
        d.text((m / 2, r * s + s / 2), str(8 - r), font=font(18), fill=0, anchor="mm")
    for c in range(8): d.text((m + c * s + s / 2, 8 * s + 13), "abcdefgh"[c], font=font(18), fill=0, anchor="mm")
    d.rectangle([m, 0, m + 8 * s, 8 * s], outline=0, width=2)
    return im

def scan_board(b, size=400):
    g = page(b["page"], b.get("rot", False)); y0, y1, x0, x1 = b["box"]; h = y1 - y0
    c = g.crop((x0 - int(.06 * h), y0 - int(.2 * h), x1 + int(.06 * h), y1 + int(.04 * h)))
    return c.resize((size, int(size * c.size[1] / c.size[0])), Image.LANCZOS)

flag = {}
for i, b in enumerate(B):
    v = V[b["n"]]; pos = v["pos"]; why = []
    if not v["ok"]: why.append("answer does not replay")
    if any(PR[i, j].max() < 0.9 and SQ[j] not in v.get("proven", {}) for j in range(32)): why.append("unsure square")
    if any((c == "w" and s[1] == "8") or (c == "b" and s[1] == "1") for s, c in pos.items()): why.append("man on last rank")
    w = sum(1 for c in pos.values() if c.lower() == "w"); k = sum(1 for c in pos.values() if c.lower() == "b")
    if abs(w - k) > 2 or w > 12 or k > 12: why.append("material")
    if why: flag[b["n"]] = why
rest = [b["n"] for b in B if b["n"] not in flag]
sample = sorted(random.sample(rest, 160))
todo = sorted(flag) + sample
byn = {b["n"]: b for b in B}
index = {"pos": {}, "lab": {}, "ans": {}, "flagged": flag, "sample": sample}
for k in range(0, len(todo), 4):
    sheet = Image.new("L", (1640, 1040), 255); d = ImageDraw.Draw(sheet); name = "pos_%03d.png" % (k // 4)
    for j, n in enumerate(todo[k:k + 4]):
        ox, oy = (j % 2) * 820 + 10, (j // 2) * 520 + 6
        d.text((ox, oy), "No %d   stars: %d" % (n, byn[n]["stars"]), font=font(26), fill=0)
        sheet.paste(scan_board(byn[n]), (ox, oy + 36)); sheet.paste(draw_pos(V[n]["pos"]), (ox + 410, oy + 36 + 70))
        d.text((ox + 410, oy + 40), "recognised:", font=font(20), fill=90)
    sheet.save(out + "/" + name); index["pos"][name] = todo[k:k + 4]

lab = sorted({b["n"] for b in B if b["stars"] != b["stars_ocr"] or b["stars"] not in (1, 2, 3) or b["ocr"] != b["n"]} - set(todo))
for k in range(0, len(lab), 30):
    sheet = Image.new("L", (1560, 10 * 104 + 10), 255); d = ImageDraw.Draw(sheet); name = "lab_%03d.png" % (k // 30)
    for j, n in enumerate(lab[k:k + 30]):
        b = byn[n]; g = page(b["page"], b.get("rot", False)); y0, y1, x0, x1 = b["box"]; h = y1 - y0
        c = g.crop((x0 - int(.1 * h), y0 - int(.2 * h), x1 + int(.1 * h), y0 + int(.03 * h))); c = c.resize((int(c.size[0] * 0.62), int(c.size[1] * 0.62)), Image.LANCZOS)
        ox, oy = (j % 3) * 520 + 6, (j // 3) * 104 + 6
        d.text((ox, oy + 20), "No %d\nstars %d" % (n, b["stars"]), font=font(20), fill=0); sheet.paste(c, (ox + 112, oy))
    sheet.save(out + "/" + name); index["lab"][name] = lab[k:k + 30]

notes = set(json.load(open(work + "/answer_notes.json"))) if os.path.exists(work + "/answer_notes.json") else set()
edges = set()
ns = sorted(A)
for n in ns:
    if n - 1 in A and A[n]["segs"][0][0] != A[n - 1]["segs"][-1][0]: edges |= {n - 1, n}
ans = sorted(notes | edges | set(random.sample(ns, 100)))
for k in range(0, len(ans), 14):
    sheet = Image.new("L", (1600, 14 * 78 + 8), 255); d = ImageDraw.Draw(sheet); name = "ans_%03d.png" % (k // 14)
    for j, n in enumerate(ans[k:k + 14]):
        pg, x0, y0, x1, y1 = A[n]["segs"][0]; g = page(pg); s = 300 / 72
        c = g.crop((int((x0 - 6) * s), int((y0 - 2) * s), int(min(x1 + 4, x0 + 420) * s), int((y0 + 15) * s))); c = c.resize((int(c.size[0] * 0.8), int(c.size[1] * 0.8)), Image.LANCZOS)
        d.text((6, j * 78 + 22), "No %d" % n, font=font(24), fill=0); sheet.paste(c, (130, j * 78 + 6))
    sheet.save(out + "/" + name); index["ans"][name] = ans[k:k + 14]
json.dump(index, open(out + "/index.json", "w"))
print("position sheets", len(index["pos"]), "boards", len(todo), "(flagged %d + sample %d)" % (len(flag), len(sample)))
import collections
print(collections.Counter(w for ws in flag.values() for w in ws))
print("label sheets", len(index["lab"]), "labels", len(lab), "| answer sheets", len(index["ans"]), "answers", len(ans))
