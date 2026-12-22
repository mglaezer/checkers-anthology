"""Learn what an empty square, a white piece and a black piece look like from the boards whose printed answer already replays, then classify every square.
Usage: classify.py WORKDIR -> WORKDIR/probs.npy"""
import sys, json
import numpy as np
from sklearn.neural_network import MLPClassifier
work = sys.argv[1]
B = json.load(open(work + "/boards.json")); V = {r["n"]: r for r in json.load(open(work + "/verify.json"))}
P = np.load(work + "/patches.npy").astype(np.float32)
SQ = [c + str(r) for r in range(8, 0, -1) for c in "abcdefgh" if ("abcdefgh".index(c) + r) % 2 == 1]
CLS = ["", "w", "b", "W", "B"]
X = 1 - P / 255.0
X = X / np.maximum(np.percentile(X.reshape(len(X), -1), 98, axis=1), 0.2)[:, None, None, None]   # faint pages: scale each board to its own darkest ink
X = X.reshape(len(X), 32, 400)
ok = [i for i, b in enumerate(B) if V[b["n"]]["ok"]]
# only squares the replayed line proves; a piece that took no part in the line may have been misread without the replay noticing
y = np.array([[CLS.index(V[B[i]["n"]]["proven"][s]) if s in V[B[i]["n"]]["proven"] else -1 for s in SQ] for i in ok])
rng = np.random.default_rng(0)
perm = rng.permutation(len(ok)); cut = int(len(ok) * 0.85)
def fit(idx, seed=0):
    Xt = X[[ok[i] for i in idx]].reshape(-1, 400); yt = y[idx].ravel()
    Xt, yt = Xt[yt >= 0], yt[yt >= 0]
    gain = rng.uniform(0.45, 1.0, (len(Xt), 1)).astype(np.float32)
    Xa = np.concatenate([Xt, Xt * gain + rng.normal(0, 0.04, Xt.shape).astype(np.float32)]); ya = np.concatenate([yt, yt])
    return MLPClassifier(hidden_layer_sizes=(256, 64), max_iter=60, early_stopping=True, random_state=seed).fit(Xa, ya)
m = fit(perm[:cut])
Xh = X[[ok[i] for i in perm[cut:]]].reshape(-1, 400); yh = y[perm[cut:]].ravel()
ph = m.predict(Xh)
print("trained on", cut, "boards; held-out boards", len(perm) - cut, "proven squares", int((yh >= 0).sum()), "accuracy on them %.4f" % (ph == yh)[yh >= 0].mean(), "boards with an error", int(((ph != yh) & (yh >= 0)).reshape(-1, 32).any(axis=1).sum()))
# three nets averaged: a single one changes its mind on faintly printed pieces from run to run
full = np.zeros((len(X) * 32, len(CLS)), np.float32)
for seed in range(3):
    m = fit(perm, seed)
    full[:, m.classes_] += m.predict_proba(X.reshape(-1, 400)) / 3
np.save(work + "/probs.npy", full.reshape(len(B), 32, len(CLS)))
print("classes seen", [CLS[c] for c in m.classes_], "squares below 0.9", int((full.max(axis=1) < 0.9).sum()))
