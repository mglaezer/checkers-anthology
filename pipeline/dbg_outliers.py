
import sys, json
import numpy as np
from PIL import Image, ImageDraw
work, out = sys.argv[1], sys.argv[2]
B = json.load(open(work + "/boards.json")); V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}
P = np.load(work + "/patches.npy").astype(np.float32)
SQ = [c + str(r) for r in range(8, 0, -1) for c in "abcdefgh" if ("abcdefgh".index(c) + r) % 2 == 1]
X = 1 - P / 255.0
X = X / np.maximum(np.percentile(X.reshape(len(X), -1), 98, axis=1), 0.2)[:, None, None, None]
for cls in "wb":
    idx = [(i, j) for i, b in enumerate(B) for j, s in enumerate(SQ) if V[b["n"]]["pos"].get(s) == cls]
    M = np.array([X[i, j].ravel() for i, j in idx])
    mu = M.mean(0); U, S, Vt = np.linalg.svd(M - mu, full_matrices=False)
    Z = (M - mu) @ Vt[:20].T
    resid = np.linalg.norm((M - mu) - Z @ Vt[:20], axis=1) + np.linalg.norm(Z / S[:20] * np.sqrt(len(M)), axis=1) * 0.3
    top = np.argsort(-resid)[:84]
    sheet = Image.new("L", (12 * 84, 7 * 100), 255); d = ImageDraw.Draw(sheet)
    for k, t in enumerate(top):
        i, j = idx[t]; b = B[i]; y0, y1, x0, x1 = b["box"]; s = SQ[j]
        g = Image.open("%s/pages/p-%03d.png" % (work, b["page"]))
        if b.get("rot"): g = g.rotate(90, expand=True)
        c, r = "abcdefgh".index(s[0]), 8 - int(s[1]); ch = (y1 - y0) / 8
        cell = g.crop((int(x0 + c * ch - 6), int(y0 + r * ch - 6), int(x0 + (c + 1) * ch + 6), int(y0 + (r + 1) * ch + 6))).resize((80, 80))
        sheet.paste(cell, (k % 12 * 84 + 2, k // 12 * 100 + 2)); d.text((k % 12 * 84 + 2, k // 12 * 100 + 84), "%d %s" % (b["n"], s), fill=0)
    sheet.save("%s/out_%s.png" % (out, cls))
