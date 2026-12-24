"""Second reading of the problems that do not replay, from another scan of the same edition (600 dpi, pages 81-82 missing).
Each old page is matched to its page in the new scan; the answer is cropped there and OCRed again, and the diagram's squares are classified again.
Usage: rescan.py PDF2 WORKDIR -> WORKDIR/rescan.json {n: {"texts": [...], "pos": {...}}}   (needs opencv)"""
import sys, json, os, re, subprocess, tempfile
import cv2, numpy as np
from multiprocessing import Pool
from PIL import Image
pdf2, work = sys.argv[1], sys.argv[2]
out = work + "/scan2"
A = {int(k): v for k, v in json.load(open(work + "/answers.json")).items()}
V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}; B = json.load(open(work + "/boards.json"))
SQ = [f + str(r) for r in range(8, 0, -1) for f in "abcdefgh" if ("abcdefgh".index(f) + r - 1) % 2 == 0]
CLS = ["", "w", "b", "W", "B"]
S = 0.728      # size of the new scan at 150 dpi against the old one at 150 dpi

def newpage(p, dpi):
    f = "%s/n-%03d-%d.png" % (out, p, dpi)
    if not os.path.exists(f):
        t = "%s.%d" % (f[:-4], os.getpid())
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(p), "-l", str(p), "-gray", "-png", "-singlefile", pdf2, t], check=True)
        os.replace(t + ".png", f)
    return cv2.imread(f, 0)

def match(old, new):
    orb = cv2.ORB_create(6000)
    k1, d1 = orb.detectAndCompute(old, None); k2, d2 = orb.detectAndCompute(new, None)
    if d1 is None or d2 is None: return None, 0
    g = [a for a, b in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(d1, d2, k=2) if a.distance < 0.8 * b.distance]
    if len(g) < 10: return None, 0
    P1 = np.float32([k1[a.queryIdx].pt for a in g]); P2 = np.float32([k2[a.trainIdx].pt for a in g])
    M, inl = cv2.estimateAffinePartial2D(P1, P2, ransacReprojThreshold=4)
    if M is not None and abs(M[0][0] - S) < 0.012 and abs(M[0][1]) < 0.01: return M, int(inl.sum())
    # both scans are the same print at a fixed size ratio, so when RANSAC locks onto a repeated board grid let the matches vote for the shift alone
    T = P2 - S * P1; q = np.round(T / 6).astype(int)
    keys, cnt = np.unique(q, axis=0, return_counts=True); k = keys[cnt.argmax()]
    near = np.abs(q - k).max(axis=1) <= 1; t = T[near].mean(axis=0)
    return np.array([[S, 0, t[0]], [0, S, t[1]]]), int(near.sum())

def register(p):
    """(matches, page of the new scan, old 150 dpi pixels -> new 150 dpi pixels)"""
    f = "%s/reg-%03d.json" % (out, p)
    if os.path.exists(f): return json.load(open(f))
    old = cv2.imread("%s/pages/p-%03d.png" % (work, p), 0); old = cv2.resize(old, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    best = (0, None, None)
    # the new scan has two extra leaves at the front and lacks book pages 81-82, so the shift is +2 and then 0; diagram pages look alike, so a free search matches the wrong page
    for q in ((p + 2,) if p < 79 else (p,) if p > 84 else (p + 2, p + 1, p)):
        M, n = match(old, newpage(q, 150))
        if n > best[0]: best = (n, q, M.tolist())
    json.dump(best, open(f, "w")); return best

def answer(n):
    ims = []
    for p, x0, y0, x1, y1 in A[n]["segs"]:
        k, q, M = register(p)
        if not M or k < 40: return n, []
        M = np.array(M); big = newpage(q, 600)
        (a, b), (c, d) = ((np.array([[x0 - 3, y0 - 3], [x1 + 3, y1 + 3]]) * 300 / 72 / 2 @ M[:, :2].T) + M[:, 2]) * 4
        im = big[max(0, int(b)):int(d), max(0, int(a)):int(c)]
        if im.size == 0: return n, []
        ims.append(im)
    W = max(i.shape[1] for i in ims); im = np.full((sum(i.shape[0] for i in ims) + 80, W + 80), 255, np.uint8); y = 40
    for i in ims: im[y:y + i.shape[0], 40:40 + i.shape[1]] = i; y += i.shape[0]
    res = []
    for sc in (0.5, 0.75):
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            cv2.imwrite(f.name, cv2.resize(im, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA))
            for psm in ("6", "4"):
                t = subprocess.run(["tesseract", f.name, "-", "--psm", psm, "-l", "eng"], capture_output=True, text=True).stdout.replace("\n", " ")
                t = t.split(".", 1)[1] if "." in t[:8] else t      # drop the answer's own number
                res += [t] + ([tidy(t)] if tidy(t) != t else [])
    return n, res

def tidy(t):
    """tesseract's habits on this scan: f comes out as a currency sign, a bracket, i, l, t or 1; g before a digit as 9"""
    t = re.sub(r"[£{\[]", "f", t).replace("€", "e")
    t = re.sub(r"(?<![A-Za-z0-9])([a-h])[i1lt]([1-8])(?![A-Za-z0-9])", r"\1f\2", t)
    t = re.sub(r"(?<![A-Za-z0-9])[i1lt]([a-h][1-8])(?![A-Za-z0-9])", r"f\1", t)
    t = re.sub(r"(?<![A-Za-z0-9])[ilt1](\s?:\s?[a-h1il9])", r"f\1", t)
    t = re.sub(r"(:\s?)[1il]\s?([1-8])(?![0-9])", r"\1f\2", t)
    t = re.sub(r"(?<![A-Za-z0-9])9([1-8])(?![0-9])", r"g\1", t)
    return re.sub(r"(?<![A-Za-z])([a-h][a-h])S(?![A-Za-z])", r"\g<1>5", t)

def patches(p):
    k, q, M = register(p); res = []
    for i, b in enumerate(B):
        if b["page"] != p or b["rot"] or not M or k < 40: continue
        M2 = np.array(M); g = newpage(q, 300); y0, y1, x0, x1 = b["box"]
        (X0, Y0), (X1, Y1) = ((np.array([[x0, y0], [x1, y1]]) / 2 @ M2[:, :2].T) + M2[:, 2]) * 2
        ch, cw = (Y1 - Y0) / 8, (X1 - X0) / 8; pats = []
        for s in SQ:
            c, r = "abcdefgh".index(s[0]), 8 - int(s[1])
            full = g[max(0, int(Y0 + r * ch)):int(Y0 + (r + 1) * ch), max(0, int(X0 + c * cw)):int(X0 + (c + 1) * cw)]
            if full.size == 0: break
            pats.append(np.asarray(Image.fromarray(full).resize((20, 20), Image.BOX), dtype=np.uint8))
        if len(pats) == 32: res.append((i, np.array(pats)))
    return res

def squares(todo, pool):
    """the same classifier as classify.py, trained on the new scan's own squares"""
    from sklearn.neural_network import MLPClassifier
    P = np.zeros((len(B), 32, 20, 20), np.float32); have = np.zeros(len(B), bool)
    for res in pool.map(patches, sorted({b["page"] for b in B})):
        for i, pats in res: P[i] = pats; have[i] = True
    X = 1 - P / 255.0
    X = (X / np.maximum(np.percentile(X.reshape(len(X), -1), 98, axis=1), 0.2)[:, None, None, None]).reshape(len(X), 32, 400)
    ok = [i for i, b in enumerate(B) if V[b["n"]]["ok"] and have[i]]
    y = np.array([[CLS.index(V[B[i]["n"]]["proven"][s]) if s in V[B[i]["n"]]["proven"] else -1 for s in SQ] for i in ok]).ravel()
    Xt = X[ok].reshape(-1, 400)[y >= 0]; yt = y[y >= 0]
    rng = np.random.default_rng(0); full = np.zeros((len(todo) * 32, len(CLS)), np.float32)
    idx = [i for i, b in enumerate(B) if b["n"] in todo and have[i]]
    for seed in range(3):
        gain = rng.uniform(0.45, 1.0, (len(Xt), 1)).astype(np.float32)
        m = MLPClassifier(hidden_layer_sizes=(256, 64), max_iter=60, early_stopping=True, random_state=seed).fit(np.concatenate([Xt, Xt * gain + rng.normal(0, 0.04, Xt.shape).astype(np.float32)]), np.concatenate([yt, yt]))
        full[:len(idx) * 32, m.classes_] += m.predict_proba(X[idx].reshape(-1, 400)) / 3
    best = full[:len(idx) * 32].argmax(axis=1).reshape(len(idx), 32)
    return {B[i]["n"]: {s: CLS[c] for s, c in zip(SQ, row) if c} for i, row in zip(idx, best)}

if __name__ == "__main__":
    os.makedirs(out, exist_ok=True)
    old = json.load(open(work + "/rescan.json")) if os.path.exists(work + "/rescan.json") else {}
    todo = [n for n, r in V.items() if (not r["ok"] or r.get("short")) and str(n) not in old]
    with Pool(8) as p:
        p.map(register, sorted({s[0] for n in todo for s in A[n]["segs"]} | {b["page"] for b in B}))
        texts = dict(p.map(answer, todo)); pos = squares(set(todo), p)
    # problems read on an earlier run now replay, so they are no longer in todo; their readings must stay
    old.update({str(n): {"texts": texts[n], "pos": pos.get(n)} for n in todo})
    json.dump(old, open(work + "/rescan.json", "w"), ensure_ascii=False)
    print("problems read again", len(todo), "answers", sum(1 for n in todo if texts[n]), "diagrams", len(pos))
