
import sys, json
import numpy as np
from PIL import Image
work, n, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
B = json.load(open(work + "/boards.json")); b = next(x for x in B if x["n"] == n)
g = Image.open("%s/pages/p-%03d.png" % (work, b["page"])).convert("L")
if b.get("rot"): g = Image.fromarray(np.rot90(np.asarray(g)).copy())
y0, y1, x0, x1 = b["box"]
g.crop((x0 - 60, y0 - 110, x1 + 60, y1 + 60)).resize((330, 370)).save(out)
print(b["page"], b["box"], b.get("rot"), g.size)
