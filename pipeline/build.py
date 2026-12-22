"""Write the site data: data.js, a/N.png (printed answer), b/N.png (scanned diagram, only where the answer did not replay).
Usage: build.py WORKDIR SITEDIR"""
import sys, json, os
import numpy as np
from PIL import Image
from multiprocessing import Pool
work, site = sys.argv[1], sys.argv[2]
B = json.load(open(work + "/boards.json")); V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}
A = {int(k): v for k, v in json.load(open(work + "/answers.json")).items()}
STARS = json.load(open(work + "/stars_fix.json")) if os.path.exists(work + "/stars_fix.json") else {}   # star counts a reviewer read differently

def small(im, scale):
    im = im.resize((max(1, int(im.size[0] * scale)), max(1, int(im.size[1] * scale))), Image.LANCZOS)
    return im.quantize(4)

def do_page(pg):
    g = Image.open("%s/pages/p-%03d.png" % (work, pg)).convert("L"); s = 300 / 72; out = {}
    for n, a in A.items():
        for k, (p, x0, y0, x1, y1) in enumerate(a["segs"]):
            if p == pg: out[(n, k)] = g.crop((int((x0 - 5) * s), int((y0 - 1.5) * s), int((x1 + 5) * s), int((y1 + 1.5) * s)))
    return out

def do_board(b):
    g = Image.open("%s/pages/p-%03d.png" % (work, b["page"])).convert("L")
    if b.get("rot"): g = Image.fromarray(np.rot90(np.asarray(g)).copy())
    y0, y1, x0, x1 = b["box"]; h = y1 - y0
    small(g.crop((x0 - int(.05 * h), y0 - int(.19 * h), x1 + int(.05 * h), y1 + int(.03 * h))), 0.6).save("%s/b/%d.png" % (site, b["n"]), optimize=True)

if __name__ == "__main__":
    for d in ("a", "b"):
        os.makedirs(site + "/" + d, exist_ok=True)
        for f in os.listdir(site + "/" + d): os.remove(site + "/" + d + "/" + f)
    pages = sorted({s[0] for a in A.values() for s in a["segs"]})
    parts = {}
    with Pool(8) as pool:
        for o in pool.imap_unordered(do_page, pages): parts.update(o)
        for n, a in A.items():
            ims = [parts[(n, k)] for k in range(len(a["segs"]))]
            W = max(i.size[0] for i in ims); im = Image.new("L", (W, sum(i.size[1] for i in ims)), 255); y = 0
            for i in ims: im.paste(i, (0, y)); y += i.size[1]
            small(im, 0.62).save("%s/a/%d.png" % (site, n), optimize=True)
        pool.map(do_board, [b for b in B if not V[b["n"]]["ok"]])
    data = []
    for b in sorted(B, key=lambda b: b["n"]):
        v = V[b["n"]]
        d = {"n": b["n"], "stars": STARS.get(str(b["n"]), b["stars"]), "pos": v["pos"], "line": v["line"], "v": 2 if v["ok"] else 1 if v["line"] else 0}
        if v["side"] == "b" and v["line"]: d["side"] = "b"
        if v.get("seen"): d["seen"] = 1
        data.append(d)
    open(site + "/data.js", "w").write("const DATA=" + json.dumps(data, separators=(",", ":")) + ";\n")
    sz = lambda d: sum(os.path.getsize(site + "/" + d + "/" + f) for f in os.listdir(site + "/" + d))
    import collections
    print("stars", sorted(collections.Counter(d["stars"] for d in data).items()))
    print("problems", len(data), "verified", sum(1 for d in data if d["v"] == 2), "| data.js %.2f MB, answers %.1f MB (%d files), diagrams %.1f MB (%d files)" % (os.path.getsize(site + "/data.js") / 1e6, sz("a") / 1e6, len(os.listdir(site + "/a")), sz("b") / 1e6, len(os.listdir(site + "/b"))))
