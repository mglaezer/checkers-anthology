"""Find every diagram on the rendered pages and measure each dark square.
Usage: boards.py PDF WORKDIR FIRST LAST
Writes WORKDIR/boards.json (one record per diagram, reading order) and WORKDIR/patches.npy."""
import sys, json, re, subprocess, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from multiprocessing import Pool

SQ = [f + str(r) for r in range(8, 0, -1) for f in "abcdefgh" if ("abcdefgh".index(f) + r - 1) % 2 == 0]

def find_boards(g):
    # faintly printed pages have thin, broken frames: use a softer threshold and thicken by a pixel before looking for long lines
    a = g < 175
    H, W = a.shape
    L = int(W * 0.05)
    fa = ndi.binary_dilation(a, structure=np.ones((3, 3), bool))
    frame = ndi.binary_opening(fa, structure=np.ones((1, L), bool)) | ndi.binary_opening(fa, structure=np.ones((L, 1), bool))
    lab, n = ndi.label(frame, structure=np.ones((3, 3), bool))
    out = []
    for sl in ndi.find_objects(lab):
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        w, h = x1 - x0, y1 - y0
        if w < W * 0.12 or w > W * 0.45 or abs(w - h) > 0.1 * w: continue
        sub = a[y0:y1, x0:x1]
        col = sub[h // 4: 3 * h // 4].mean(axis=0); row = sub[:, w // 4: 3 * w // 4].mean(axis=1)
        l = 0
        while l < 40 and col[l] > 0.6: l += 1
        r = w
        while r > w - 40 and col[r - 1] > 0.6: r -= 1
        t = 0
        while t < 40 and row[t] > 0.6: t += 1
        bt = h
        while bt > h - 40 and row[bt - 1] > 0.6: bt -= 1
        out.append((y0 + t, y0 + bt, x0 + l, x0 + r, 1))
    out.sort(key=lambda b: -(b[1] - b[0]))
    keep = []
    for b in out:
        if all(min(b[1], k[1]) - max(b[0], k[0]) < 50 or min(b[3], k[3]) - max(b[2], k[2]) < 50 for k in keep): keep.append(b)
    out = keep
    if out:
        size = int(np.median([b[1] - b[0] for b in out]))
        def cluster(vals):
            cs = []
            for v in sorted(vals):
                if cs and v - cs[-1][-1] < 150: cs[-1].append(v)
                else: cs.append([v])
            return [int(np.median(c)) for c in cs]
        ys, xs = cluster([b[0] for b in out]), cluster([b[2] for b in out])
        # a whole row can be missed; rows sit one pitch apart
        if len(ys) >= 2:
            d = np.diff(ys); pitch = min(d)
            if size * 1.3 < pitch < size * 1.8:
                for y, gap in zip(list(ys), d):
                    for k in range(1, int(round(gap / pitch))): ys.append(int(y + k * gap / round(gap / pitch)))
                ys.sort()
        for y in ys:
            for x in xs:
                # a frame the scan broke: inferred from the grid, kept only if a diagram number sits above it
                if not any(min(b[1], y + size) - max(b[0], y) > 50 and min(b[3], x + size) - max(b[2], x) > 50 for b in out):
                    out.append((y, y + size, x, x + size, 0))
    out.sort(key=lambda b: b[0])
    rows, cur = [], []
    for b in out:
        if cur and b[0] - cur[0][0] > 150:
            rows.append(cur); cur = []
        cur.append(b)
    if cur: rows.append(cur)
    return [b for row in rows for b in sorted(row, key=lambda b: b[2])]

def measure(g, b):
    a = g < 128; soft = 1 - g / 255.0
    y0, y1, x0, x1 = b[:4]
    ch, cw = (y1 - y0) / 8, (x1 - x0) / 8
    feats, patches = {}, []
    for s in SQ:
        c, r = "abcdefgh".index(s[0]), 8 - int(s[1])
        m = 0.12
        cy0, cy1 = int(y0 + (r + m) * ch), int(y0 + (r + 1 - m) * ch)
        cx0, cx1 = int(x0 + (c + m) * cw), int(x0 + (c + 1 - m) * cw)
        cell = a[cy0:cy1, cx0:cx1]
        w = max(3, int(cw * 0.22))
        dens = ndi.uniform_filter(cell.astype(float), size=w)
        blk = float(dens[w // 2: -w // 2, w // 2: -w // 2].max())
        holes = ndi.binary_fill_holes(cell) & ~cell
        hl, hn = ndi.label(holes)
        hole = float(np.bincount(hl.ravel())[1:].max() / cell.size) if hn else 0.0
        gc = ndi.gaussian_filter(soft[cy0:cy1, cx0:cx1], sigma=cw * 0.07)
        hh, ww = gc.shape
        core = gc[int(hh * .15):int(hh * .85), int(ww * .15):int(ww * .85)]
        feats[s] = (round(blk, 3), round(hole, 4), round(float(core.min()), 3), round(float(core.max()), 3))
        full = g[int(y0 + r * ch):int(y0 + (r + 1) * ch), int(x0 + c * cw):int(x0 + (c + 1) * cw)]
        patches.append(np.asarray(Image.fromarray(full).resize((20, 20), Image.BOX), dtype=np.uint8))
    return feats, np.array(patches)

def words(pdf, page):
    x = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"], capture_output=True, text=True).stdout
    return [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', x)]

def do_page(args):
    pdf, work, page = args
    path = "%s/pages/p-%03d.png" % (work, page)
    g = np.asarray(Image.open(path).convert("L"))
    ws = words(pdf, page); k = 300 / 72
    # a few pages are printed sideways; turn them upright (the text layer no longer lines up, so labels are not read there)
    rot = g.shape[1] > g.shape[0]
    if rot: g = np.rot90(g).copy(); ws = []
    recs, pats = [], []
    for b in find_boards(g):
        y0, y1, x0, x1, solid = b; h = y1 - y0
        label, raw, besty = None, "", -1
        near = []
        for xa, ya, xb, yb, w in ws:
            cx, cy = (xa + xb) / 2 * k, yb * k
            if x0 - 0.15 * h < cx < x1 + 0.15 * h and y0 - 0.4 * h < cy < y0 + 5:
                near.append((cy, xa, w))
                m = re.match(r"(\d{1,4})", w)
                if m and cy > besty: label, besty = int(m.group(1)), cy
        raw = " ".join(w for cy, xa, w in sorted(near, key=lambda t: t[1]) if abs(cy - besty) < 25) if besty > 0 else ""
        if not solid and float((g[y0:y1, x0:x1] < 175).mean()) < 0.17: continue   # inferred from the grid but there is no diagram there
        feats, p = measure(g, b)
        recs.append({"page": page, "box": [int(v) for v in b[:4]], "solid": solid, "rot": bool(rot), "ocr": label, "raw": raw, "feats": feats})
        pats.append(p)
    return recs, pats

if __name__ == "__main__":
    pdf, work, first, last = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    todo = [p for p in range(first, last + 1) if not os.path.exists("%s/pages/p-%03d.png" % (work, p))]
    if todo:
        subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-f", str(first), "-l", str(last), pdf, work + "/pages/p"], check=True)
    with Pool(8) as pool:
        res = pool.map(do_page, [(pdf, work, p) for p in range(first, last + 1)])
    recs = [r for rs, ps in res for r in rs]
    pats = np.concatenate([np.array(ps) for rs, ps in res if ps])
    json.dump(recs, open(work + "/boards.json", "w"))
    np.save(work + "/patches.npy", pats)
    print(len(recs), "boards on", sum(1 for rs, ps in res if rs), "pages; patches", pats.shape)
