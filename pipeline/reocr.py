"""Second reading of the printed answers that did not replay: OCR the answer crop again and try that text.
Usage: reocr.py WORKDIR -> WORKDIR/reocr.json {n: text}"""
import sys, json, subprocess, os, tempfile
from multiprocessing import Pool
from PIL import Image
sys.path.insert(0, __file__.rsplit("/", 1)[0])
work = sys.argv[1]
A = {int(k): v for k, v in json.load(open(work + "/answers.json")).items()}
V = json.load(open(work + "/verify.json"))

def ocr(n):
    s = 300 / 72; ims = []
    for pg, x0, y0, x1, y1 in A[n]["segs"]:
        g = Image.open("%s/pages/p-%03d.png" % (work, pg)).convert("L")
        ims.append(g.crop((int((x0 - 5) * s), int((y0 - 2) * s), int((x1 + 5) * s), int((y1 + 2) * s))))
    W = max(i.size[0] for i in ims); im = Image.new("L", (W + 40, sum(i.size[1] for i in ims) + 40), 255); y = 20
    for i in ims: im.paste(i, (20, y)); y += i.size[1]
    out = {}
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        im.save(f.name)
        for psm in ("6", "4"):
            out[psm] = subprocess.run(["tesseract", f.name, "-", "--psm", psm, "-l", "eng"], capture_output=True, text=True).stdout.replace("\n", " ")
    return n, out

if __name__ == "__main__":
    todo = [r["n"] for r in V if not r["ok"]]
    with Pool(8) as p: res = dict(p.map(ocr, todo))
    import solve
    pos = {r["n"]: r["pos"] for r in V}; good = {}
    for n, texts in res.items():
        for t in texts.values():
            t = t.split(".", 1)[1] if "." in t[:8] else t      # drop the answer's own number
            r = solve.replay(pos[n], solve.parse(t))
            if r["ok"]: good[n] = t; break
    json.dump(good, open(work + "/reocr.json", "w"), ensure_ascii=False)
    print("re-read", len(todo), "answers; now replay:", len(good))
    for n in list(res)[:3]: print(n, res[n]["6"][:160])
