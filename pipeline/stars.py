"""Count the difficulty stars printed after each diagram number, from the image; the text layer is the cross-check.
Usage: stars.py WORKDIR -> adds "stars", "stars_ocr" to boards.json"""
import sys, json, re
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
work = sys.argv[1]
B = json.load(open(work + "/boards.json"))
pages = {}
def page(b):
    k = b["page"]
    if k not in pages:
        g = np.asarray(Image.open("%s/pages/p-%03d.png" % (work, k)).convert("L"))
        pages[k] = np.rot90(g).copy() if b.get("rot") else g
    return pages[k]
dis = []
for b in B:
    g = page(b); y0, y1, x0, x1 = b["box"]; h = y1 - y0
    strip = g[max(0, y0 - int(0.2 * h)):y0 - 8, max(0, x0 - int(0.1 * h)):x1 + int(0.1 * h)] < 140
    lab, n = ndi.label(strip)
    for k, s in enumerate(ndi.find_objects(lab), 1):
        hh, ww = s[0].stop - s[0].start, s[1].stop - s[1].start
        if ww >= 2.2 * hh and hh <= 7: strip[s][lab[s] == k] = False      # the bars of "=" would otherwise pass for a star
        if hh > 60 or ww > 60 or (ww <= 3 and hh > 12): strip[s][lab[s] == k] = False   # scan lines and frame fragments
    strip = ndi.binary_dilation(strip, structure=np.ones((3, 3), bool), iterations=2 if "--wide" in sys.argv else 1)   # a star often prints as separate petals
    lab, n = ndi.label(strip)
    boxes = ndi.find_objects(lab)
    digit = max([s[0].stop - s[0].start for s in boxes], default=0)
    top = min([s[0].start for s in boxes if (s[0].stop - s[0].start) > 0.8 * digit], default=0)
    stars = 0
    for s in boxes:
        hh, ww = s[0].stop - s[0].start, s[1].stop - s[1].start
        # a star: clearly shorter than a digit, roughly square, sitting high
        if 0.42 * digit <= hh <= 0.75 * digit and 0.6 <= ww / hh <= 3.7 and s[0].start <= top + 0.3 * digit and s[0].stop <= top + 0.85 * digit: stars += max(1, round(ww / hh))   # neighbouring stars can touch
    b["stars"] = stars
    m = re.search(r"\d[^*]*?((?:\s?[*•'\"]){1,3})", b["raw"] or "")
    b["stars_ocr"] = b["raw"].count("*") if b["raw"] else None
    if b["stars_ocr"] is not None and b["stars_ocr"] != stars: dis.append((b["n"], stars, b["stars_ocr"], b["raw"]))
json.dump(B, open(work + "/boards.json", "w"))
import collections
print("stars from image", sorted(collections.Counter(b["stars"] for b in B).items()))
print("image and text layer disagree on", len(dis), dis[:40])
