
import sys, re, subprocess
pdf, page, pat = sys.argv[1], sys.argv[2], sys.argv[3]
x = subprocess.run(["pdftotext", "-bbox", "-f", page, "-l", page, pdf, "-"], capture_output=True, text=True).stdout
ws = [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', x)]
ws.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
out = []
for w in ws:
    cy = (w[1] + w[3]) / 2
    if out and abs(cy - out[-1][0]) < 4.5: out[-1][1].append(w)
    else: out.append([cy, [w]])
for cy, l in out:
    l.sort(key=lambda w: w[0])
    t = " ".join(w[4] for w in l)
    if re.search(pat, t): print("y%.0f x%.0f-%.0f | %s" % (cy, l[0][0], l[0][2], t[:70]))
