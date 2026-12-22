"""Cut the printed answers into one entry per diagram number.
Usage: answers.py PDF WORKDIR FIRST LAST -> WORKDIR/answers.json"""
import sys, json, re, subprocess
pdf, work, first, last = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
B = json.load(open(work + "/boards.json"))
K = 72 / 300
zones, seen_before = {}, {}
for b in B:
    y0, y1, x0, x1 = [v * K for v in b["box"]]; h = y1 - y0
    zones.setdefault(b["page"], []).append((x0 - 0.2 * h, y0 - 0.33 * h, x1 + 0.2 * h, y1 + 0.2 * h, b["n"]))

def lines_of(page):
    x = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"], capture_output=True, text=True).stdout
    ws = [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', x)]
    ws = [w for w in ws if not any(z[0] < (w[0] + w[2]) / 2 < z[2] and z[1] < (w[1] + w[3]) / 2 < z[3] for z in zones.get(page, []))]
    ws.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    out = []
    for w in ws:
        cy = (w[1] + w[3]) / 2
        if out and abs(cy - out[-1]["cy"]) < 4.5: out[-1]["w"].append(w)
        else: out.append({"cy": cy, "w": [w]})
    for l in out:
        l["w"].sort(key=lambda w: w[0])
        l["x0"] = l["w"][0][0]; l["x1"] = l["w"][-1][2]
        l["y0"] = min(w[1] for w in l["w"]); l["y1"] = max(w[3] for w in l["w"])
        l["text"] = " ".join(w[4] for w in l["w"]).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").replace("&quot;", '"')
    return out

FIX = str.maketrans("IlOoSBZ", "1100582")
def as_num(tok):
    m = re.fullmatch(r"([\dIlOoSBZ]{1,4})[.,:]?", tok)
    return m.group(1).translate(FIX) if m else None
def near(a, b):
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1

top_board = {}
mx = 0
for p in range(first, last + 1):
    top_board[p] = (mx, [(z[3], z[4]) for z in zones.get(p, []) if z[4]])
    mx = max([mx] + [z[4] for z in zones.get(p, []) if z[4]])
def shown(n, page, y):   # has diagram n already appeared above this line?
    before, here = top_board[page]
    return n <= before or any(n == k and yb < y + 30 for yb, k in here)   # an answer can sit beside the lower part of its own diagram row

ALL = []
for page in range(first, last + 1):
    prev_y = None
    for l in lines_of(page):
        toks = [t for t in l["w"]]
        while toks and re.fullmatch(r"[.,'\x60·•\-_~^]+|\d{1,4}\s?=?[*•]+|[=*•]+|TX|T|X", toks[0][4]): toks = toks[1:]   # specks of dirt, or a diagram label beside the answer column
        if not toks: continue
        if len(toks) == 1 and re.fullmatch(r"\d{1,3}", toks[0][4]) and (l["cy"] > 700 or l["cy"] < 60): continue   # page number
        l["toks"] = toks; l["page"] = page; l["x0"] = toks[0][0]
        l["gap"] = prev_y is not None and l["y0"] - prev_y > 24
        l["first_on_page"] = prev_y is None
        m = re.match(r"([\dIlOoSBZ]{1,4})[.,:]", toks[0][4])
        if not m and len(toks) > 2 and re.fullmatch(r"[\dIlOoSBZ]{1,4}", toks[0][4]) and toks[1][4] in ".,:":   # "145 ." read as two words
            m = re.match(r"([\dIlOoSBZ]{1,4})", toks[0][4]); toks = [toks[0]] + toks[2:]
        l["val"] = m.group(1).translate(FIX) if (m and len(toks) > 1) else None
        l["rest"] = (toks[0][4][m.end():] + " " if m else "") + " ".join(t[4] for t in (toks[1:] if m else toks))
        prev_y = l["y1"]
        ALL.append(l)
cand = [i for i, l in enumerate(ALL) if l["val"] is not None]
A, cur, open_e, last_start, notes = {}, 0, None, None, []
starts = {}
for ci, i in enumerate(cand):
    l = ALL[i]; v = l["val"]; e = cur + 1
    if last_start is not None and last_start["page"] == l["page"] and 12 < l["x0"] - last_start["x0"] < 60: continue   # indented: a continuation line that begins with a move number
    nxt = [ALL[j] for j in cand[ci + 1:ci + 12] if abs(ALL[j]["x0"] - l["x0"]) < 8 or ALL[j]["page"] != l["page"]][:3]
    nv = nxt[0]["val"] if nxt else None
    if not v.isdigit(): continue
    if int(v) == e and shown(e, l["page"], l["y0"]): n = e
    elif near(v, str(e)) and nv == str(e + 1) and shown(e, l["page"], l["y0"]): n = e; notes.append((e, "number read as " + v))
    elif 1 < int(v) - cur <= 9 and (last_start is not None and last_start["page"] == l["page"] and abs(l["x0"] - last_start["x0"]) < 5) and shown(int(v), l["page"], l["y0"]): n = int(v); notes.append((n, "start of %s not found" % list(range(e, n))))
    elif 1 < int(v) - cur <= 40 and nv == str(int(v) + 1) and len(nxt) > 1 and nxt[1]["val"] == str(int(v) + 2) and shown(int(v), l["page"], l["y0"]): n = int(v); notes.append((n, "start of %s not found" % list(range(e, n))))
    elif 1 < int(v) - cur <= 3 and nv == str(int(v) + 1) and shown(int(v), l["page"], l["y0"]): n = int(v); notes.append((n, "start of %s not found" % list(range(e, n))))
    else: continue
    starts[i] = n; cur = n; last_start = l
# Layout is the second witness: an answer's first line starts at the margin, its other lines are indented.
by_page = {}
for i in sorted(starts): by_page.setdefault(ALL[i]["page"], []).append(i)
def at_margin(i):
    c = by_page.get(ALL[i]["page"])
    if not c: return False
    j = min(c, key=lambda k: abs(k - i))
    return abs(ALL[i]["x0"] - ALL[j]["x0"]) < 6
recovered, seq = [], 0
order = sorted(starts)
def moved(l): return bool(re.search(r"[a-h]\s?[1-8]?\s?[:;]\s?[a-h]|(?<![A-Za-z])[a-h][a-h][1-8lIS](?![A-Za-z])", l["text"]))
def begin(n, l, text):
    global open_e
    open_e = {"n": n, "text": text, "segs": [[l["page"], l["x0"], l["y0"], l["x1"], l["y1"]]]}
    A[n] = open_e
for i, l in enumerate(ALL):
    has_move = moved(l)
    closes = l["gap"] or (l["first_on_page"] and i not in starts and not has_move)
    if i in starts:
        c = starts[i]
        if open_e is None or closes or seq + 1 == c: seq = c
        elif seq + 1 < c: notes.append((c, "no first line found for %s" % list(range(seq + 1, c)))); seq = c
        else:
            # more first lines than free numbers: believe the printed numbers only if the next one agrees with this one
            k = order.index(i); j = order[k + 1] if k + 1 < len(order) else None
            between = sum(1 for q in range(i + 1, j) if at_margin(q) and moved(ALL[q])) if j else 0
            if j and starts[j] == c + between + 1: notes.append((c, "an extra first line before %d; check %d..%d" % (c, c - 2, c))); seq = c
            else: seq += 1; notes.append((seq, "label says %d, lines counted say %d" % (c, seq)))
        begin(seq, l, l["rest"])
    elif open_e is not None:
        if closes: open_e = None        # blank space or a heading: the answer block is over
        elif at_margin(i) and not has_move: open_e = None   # a list or heading line, not an answer
        elif at_margin(i) and not re.match(r"(\S{1,2}\s)?([2-9]|1\d)\s?\.\s?[a-h]", l["text"]):   # a line that opens with move 2 or later continues the answer above
            seq += 1; recovered.append(seq); begin(seq, l, l["text"])
        else:
            s = open_e["segs"][-1]
            if s[0] == l["page"]: s[1] = min(s[1], l["x0"]); s[3] = max(s[3], l["x1"]); s[4] = l["y1"]
            else: open_e["segs"].append([l["page"], l["x0"], l["y0"], l["x1"], l["y1"]])
            open_e["text"] += " " + l["text"]
top = max(b["n"] for b in B)
A = {n: a for n, a in A.items() if n <= top}   # text after the last answer
for a in A.values():
    a["text"] = a["text"].replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
json.dump(A, open(work + "/answers.json", "w"), ensure_ascii=False)
json.dump(sorted({n for n, _ in notes if n in A} | {n for n in recovered if n in A}), open(work + "/answer_notes.json", "w"))
have = set(A)
print("answers", len(A), "last", max(A), "missing", [n for n in range(1, max(A) + 1) if n not in have][:80])
print("notes", len(notes), [x for x in notes if "number read as" not in x[1] and "start of" not in x[1]])
print("recovered", len(recovered), recovered[:80])
L = sorted(len(a["text"]) for a in A.values())
print("text length median", L[len(L) // 2], "max", L[-5:], "longest:", sorted(A.values(), key=lambda a: -len(a["text"]))[0]["n"])
