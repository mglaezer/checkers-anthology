"""Read a printed answer with the engine's help: at every ply take the legal move whose notation is nearest to the text, a character or so off at most."""
import re
import engine_v1 as E

# squares are consumed first, so the 4 of "b24." is read as a move number and the 2 is not
MARK = re.compile(r"[a-h]\s?[1-8]|\d{3,}|(\d{1,2})\s?((?:[.•·,]\s?){2,}|\.)")
KEEP = re.compile(r"[^A-Za-z0-9:£{\[€&]")

def markers(text):
    """the cleaned text and its move numbers: (start, end, number, is a black "3..." number)"""
    text = re.sub(r"(?<=[A-Za-z])\((?=[A-Za-z]{2})", "", text)
    t = E.strip_parens(E.normalise(text))
    t = re.sub(r"(?<![A-Za-z0-9])[lI](?=\s?\.)", "1", t)
    t = re.sub(r"(?<![A-Za-z0-9])S(?=\s?\.\s)", "5", t)
    return t, [(m.start(), m.end(), int(m.group(1)), len(m.group(2).strip()) > 1) for m in MARK.finditer(t) if m.group(1)]

def lev(a, b):
    a, b = E.CE(a), E.CE(b)      # c and e are swapped so often that the swap is not counted as a misreading
    p = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        q = [i]
        for j, cb in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (ca != cb)))
        p = q
    return p[-1]

def forms(kind, mv):
    if kind == "q": return {mv[0][0] + mv[1]}
    path = mv[0]
    return {path[0][0] + ":" + path[-1], path[0] + ":" + path[-1], ":".join([path[0][0]] + path[1:]), ":".join(path)}

def near(s, kind, mv):
    """(cost, chars used) of the best reading of this move at the start of s"""
    best = (9, 0)
    for f in forms(kind, mv):
        for L in (len(f), len(f) - 1, len(f) + 1):
            if 0 < L <= len(s):
                c = lev(f, s[:L])
                if (c, -L) < (best[0], -best[1]): best = (c, L)
    return best

def moves(board, side):
    caps = E.all_captures(board, side)
    if caps: return [("x", c) for c in caps]
    return [("q", m) for m in E.quiet_moves(board, side)]

def play(board, kind, mv):
    return (E.apply_quiet(board, mv[0], mv[1]), mv[0] + "-" + mv[1]) if kind == "q" else (E.apply_capture(board, mv), ":".join(mv[0]))

MOVE = re.compile(r"[a-h][1-8]?:[a-h]|[a-h][a-h][1-8]")

def numbered(text):
    """how many moves the main line has: the longest run 1, 2, 3... of move numbers"""
    n = 0
    for s, e, num, black in markers(text)[1]:
        if num == n + 1 and not black: n += 1
    return n
def replay(pos, text, max_total=3):
    t, ms = markers(text)
    def cut(k): return KEEP.sub("", t[ms[k][1]:ms[k + 1][0] if k + 1 < len(ms) else len(t)])
    def after(k): return KEEP.sub("", t[ms[k + 1][0]:]) if k + 1 < len(ms) else ""
    sols = []; budget = [0]
    def go(n, prev, board, line, cost, limit):
        if len(sols) > 1 or budget[0] > 4000: return
        budget[0] += 1
        ks = [k for k in range(prev + 1, len(ms)) if ms[k][2] == n and not ms[k][3]]
        if not ks:
            # a later move number with this one missing means a number was misread and the line is not whole
            if n > 2 and not any(ms[k][2] > n and not ms[k][3] for k in range(prev + 1, len(ms))): sols.append((line, cost))
            return
        # the same number printed again belongs to a side line or to the main line after one; try each in turn
        for k in ks:
            w = cut(k); last = not any(ms[j][2] == n + 1 and not ms[j][3] for j in range(k + 1, len(ms)))
            bk = next((j for j in range(k + 1, len(ms)) if ms[j][2] == n and ms[j][3]), None)
            for kind, mv in moves(board, "w"):
                c, L = near(w, kind, mv)
                if c > 1 or cost + c > limit: continue
                nb, txt = play(board, kind, mv)
                rest = w[L:]; kb = k
                # "1. de5 f:d4 or 1...d:f4": the reply printed straight after White's move is the main line
                if bk is not None and not MOVE.search(rest[:8]): rest = cut(bk); kb = bk
                opts = []
                for k2, m2 in moves(nb, "b"):
                    c2, L2 = near(rest, k2, m2)
                    if c2 <= 1 and cost + c + c2 <= limit: opts.append((c2, L2, k2, m2))
                for c2, L2, k2, m2 in sorted(opts, key=lambda o: o[0]):
                    tail = rest[L2:]
                    # text left over inside the line that still looks like a move means this reading skipped something
                    if MOVE.search(tail + after(kb) if last else tail): continue
                    nb2, txt2 = play(nb, k2, m2)
                    go(n + 1, k, nb2, line + [txt, txt2], cost + c + c2, limit)
                if last and not opts and not MOVE.search(rest + after(kb)): sols.append((line + [txt], cost + c))
    for limit in range(max_total + 1):
        sols.clear(); budget[0] = 0; go(1, -1, dict(pos), [], 0, limit)
        uniq = {tuple(l) for l, c in sols}
        if len(uniq) == 1 and len(sols[0][0]) >= 3: return {"line": sols[0][0], "cost": sols[0][1]}
        if len(uniq) > 1: return None
    return None
