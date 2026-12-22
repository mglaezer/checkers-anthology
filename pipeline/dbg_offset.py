
import sys, json
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import engine_v1 as engine, verify
B = verify.B; A = verify.A
lo, hi = int(sys.argv[2]), int(sys.argv[3])
for b in B:
    if not lo <= b["n"] <= hi: continue
    pos = verify.simple(b["feats"]); out = []
    for d in range(-3, 4):
        t = A.get(str(b["n"] + d), {}).get("text", "")
        m = engine.parse_moves(t)
        ok, line, at, why = engine.replay(dict(pos), m, "w")
        out.append("%d/%d" % (at, len(m)))
    print(b["n"], "p%d" % b["page"], b["ocr"], " ".join(out))
