
# Russian draughts: replay a printed solution on a recognised position.
import re
F = "abcdefgh"
DIRS = [(1, 1), (-1, 1), (1, -1), (-1, -1)]

def xy(s): return F.index(s[0]), int(s[1]) - 1
def sq(x, y): return F[x] + str(y + 1)
def inb(x, y): return 0 <= x < 8 and 0 <= y < 8

def captures_from(board, s):
    piece = board[s]; side = piece.lower()
    res = []
    def rec(cur, king, taken, path):
        x, y = xy(cur); found = False
        for dx, dy in DIRS:
            if king:
                i = 1
                while inb(x + dx * i, y + dy * i) and board.get(sq(x + dx * i, y + dy * i)) is None: i += 1
                ex, ey = x + dx * i, y + dy * i
            else:
                ex, ey = x + dx, y + dy
            if not inb(ex, ey): continue
            e = sq(ex, ey); ep = board.get(e)
            if ep is None or ep.lower() == side or e in taken: continue
            lands = []
            j = 1
            while inb(ex + dx * j, ey + dy * j) and board.get(sq(ex + dx * j, ey + dy * j)) is None:
                lands.append(sq(ex + dx * j, ey + dy * j))
                if not king: break
                j += 1
            if not lands: continue
            found = True
            conts = []
            for l in lands:
                k2 = king or (side == "w" and l[1] == "8") or (side == "b" and l[1] == "1")
                sub = []
                rec2(l, k2, taken | {e}, path + [l], sub)
                conts.append((l, k2, sub))
            longer = [c for c in conts if any(len(p[0]) > len(path) + 1 for p in c[2])]
            for c in (longer or conts): res_local.extend(c[2])
        return found
    def rec2(cur, king, taken, path, sink):
        nonlocal res_local
        saved = res_local; res_local = []
        if not rec(cur, king, taken, path):
            res_local.append((path, taken, king))
        sink.extend(res_local); res_local = saved
    res_local = []
    p = board.pop(s)
    out = []
    rec2(s, piece.isupper(), frozenset(), [s], out)
    board[s] = p
    return [o for o in out if o[1]]

def all_captures(board, side):
    r = []
    for s, p in list(board.items()):
        if p.lower() == side: r += captures_from(board, s)
    return r

def quiet_moves(board, side):
    r = []
    for s, p in board.items():
        if p.lower() != side: continue
        x, y = xy(s)
        for dx, dy in DIRS:
            if p.isupper():
                i = 1
                while inb(x + dx * i, y + dy * i) and sq(x + dx * i, y + dy * i) not in board:
                    r.append((s, sq(x + dx * i, y + dy * i))); i += 1
            elif dy == (1 if side == "w" else -1) and inb(x + dx, y + dy) and sq(x + dx, y + dy) not in board:
                r.append((s, sq(x + dx, y + dy)))
    return r

def apply_capture(board, cap):
    path, taken, king = cap
    b = dict(board); p = b.pop(path[0])
    for t in taken: del b[t]
    b[path[-1]] = p.upper() if king else p
    return b

def apply_quiet(board, a, z):
    b = dict(board); p = b.pop(a)
    if (p == "w" and z[1] == "8") or (p == "b" and z[1] == "1"): p = p.upper()
    b[z] = p
    return b

TOK = re.compile(r"(?<![A-Za-z])([a-h])\s?([1-8])?\s?:\s?([a-h])\s?([1-8])((?:\s?:\s?[a-h]\s?[1-8])*)|(?<![A-Za-z0-9])([a-h])([a-h])([1-8])(?![A-Za-z])")

def CE(s): return s.replace("e", "c")   # the old OCR confuses c and e

def normalise(t):
    t = t.replace("C :", "c :").replace("C:", "c:")
    t = re.sub(r"(?<=[a-h])l", "1", t)
    t = re.sub(r"(?<=[a-h])S", "5", t)
    t = re.sub(r"(?<=[a-h])I", "1", t)
    t = re.sub(r"(?<=[a-h])G", "6", t)
    t = t.replace(";", ":")
    t = re.sub(r"(?<=[a-h])St(?![a-z])", "5!", t)
    t = re.sub(r"(?<![A-Za-z])([a-h]?)cl(?=[1-8])", r"\1d", t)
    t = re.sub(r"(:\s?[a-h])[t](?![A-Za-z])", r"\g<1>1", t)
    t = re.sub(r"(:\s?[a-h])s(?![A-Za-z])", r"\g<1>5", t)
    return t

def strip_parens(t):
    prev = None
    while prev != t:
        prev = t; t = re.sub(r"\([^()]*\)", " ", t)
    return t

def parse_moves(text):
    t = strip_parens(normalise(text))
    moves = []
    for m in TOK.finditer(t):
        if m.group(6):
            moves.append(("q", m.group(6), m.group(7) + m.group(8)))
        else:
            mids = re.findall(r"[a-h]\s?[1-8]", m.group(5) or "")
            moves.append(("x", m.group(1) + (m.group(2) or ""), [m.group(3) + m.group(4)] + [s.replace(" ", "") for s in mids]))
    return moves

def replay(board, moves, side="w", i=0, line=None):
    """Depth-first over notation ambiguity. Returns (ok, played, index_of_failure, reason)."""
    line = line or []
    if i == len(moves): return True, line, i, ""
    mv = moves[i]; caps = all_captures(board, side); other = "b" if side == "w" else "w"
    best = (False, line, i, "")
    if mv[0] == "q":
        if caps: return False, line, i, "quiet move printed but a capture is mandatory"
        qm = quiet_moves(board, side)
        cands = [(a, z) for a, z in qm if a[0] == mv[1] and z == mv[2]] or [(a, z) for a, z in qm if CE(a[0]) == CE(mv[1]) and CE(z) == CE(mv[2])]
        if not cands: return False, line, i, "quiet move not legal"
        for a, z in cands:
            r = replay(apply_quiet(board, a, z), moves, other, i + 1, line + [a + "-" + z])
            if r[0]: return r
            if r[2] > best[2]: best = r
        return best
    cands = [c for c in caps if c[0][0].startswith(mv[1]) and c[0][-1] == mv[2][-1]] or [c for c in caps if CE(c[0][0]).startswith(CE(mv[1])) and CE(c[0][-1]) == CE(mv[2][-1])]
    if not cands: return False, line, i, "capture not legal"
    for c in cands:
        r = replay(apply_capture(board, c), moves, other, i + 1, line + [":".join(c[0])])
        if r[0]: return r
        if r[2] > best[2]: best = r
    return best if best[3] else (False, line, i, "capture not legal")
