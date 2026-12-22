
import sys, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
work = sys.argv[1]
B = json.load(open(work + "/boards.json"))
for n in map(int, sys.argv[2:]):
    b = next(x for x in B if x["n"] == n)
    g = np.asarray(Image.open("%s/pages/p-%03d.png" % (work, b["page"])).convert("L"))
    y0, y1, x0, x1 = b["box"]; h = y1 - y0
    strip = g[max(0, y0 - int(0.2 * h)):y0 - 8, max(0, x0 - int(0.1 * h)):x1 + int(0.1 * h)] < 140
    lab, k = ndi.label(strip)
    print(n, b["raw"], strip.shape, [(s[0].start, s[1].start, s[0].stop - s[0].start, s[1].stop - s[1].start) for s in ndi.find_objects(lab) if (s[0].stop - s[0].start) >= 4])
