"""Replay a printed answer on a position, following the move numbers so that side variations are skipped."""
import re
import engine_v1 as E

DOT = r"[.•·,]"
MASTER = re.compile(
    r"(?P<cap>(?<![A-Za-z])(?P<o>[a-h])\s?(?P<od>[1-8])?\s?:\s?(?P<t>[a-h]\s?[1-8](?:\s?:\s?[a-h]\s?[1-8])*))"
    r"|(?P<quiet>(?<![A-Za-z0-9])(?P<qa>[a-h])(?P<qb>[a-h])(?P<qd>[1-8])(?![A-Za-z]))"
    r"|(?P<loose>(?<![A-Za-z])(?P<lo>[a-h])\s?(?P<lod>[1-8])?\s?:)"
    r"|(?P<anycap>:\s?(?P<at>[a-h]\s?[1-8]))"
    r"|(?P<bnum>(?<!\d)(?P<bn>\d{1,2})\s?(?:" + DOT + r"\s?){2,})"
    r"|(?P<wnum>(?<!\d)(?P<wn>\d{1,2})\s?\.)")

def parse(text):
    # OCR reads the Cyrillic "К" inside a name as "l(" or "I("; that bracket never closes and would swallow the whole answer
    text = re.sub(r"(?<=[A-Za-z])\((?=[A-Za-z]{2})", "", text)
    t = E.strip_parens(E.normalise(text))
    t = re.sub(r"(?<![A-Za-z])([a-h])M(?![A-Za-z])", r"\1b4", t)
    t = re.sub(r"(:\s?)M(?![A-Za-z])", r"\1b4", t)
    t = re.sub(r"(?<![A-Za-z])([a-h][a-h][1-8])[lIt](?![A-Za-z])", r"\1!", t)
    t = re.sub(r"(:\s?[a-h])\s[Il](?![A-Za-z])", r"\g<1>1", t)
    t = re.sub(r"(?<![A-Za-z0-9])[lI](?=\s?\.)", "1", t)
    t = re.sub(r"(?<![A-Za-z0-9])S(?=\s?\.\s)", "5", t)
    toks, pend = [], None
    for m in MASTER.finditer(t):
        if m.group("bnum"): pend = (int(m.group("bn")), "b"); continue
        if m.group("wnum"): pend = (int(m.group("wn")), "w"); continue
        if m.group("cap"):
            tk = ["x", m.group("o") + (m.group("od") or ""), [s.replace(" ", "") for s in re.findall(r"[a-h]\s?[1-8]", m.group("t"))]]
        elif m.group("quiet"): tk = ["q", m.group("qa"), m.group("qb") + m.group("qd")]
        elif m.group("anycap"): tk = ["x", "", [m.group("at").replace(" ", "")]]   # origin unreadable
        else: tk = ["x", m.group("lo") + (m.group("lod") or ""), None]   # target unreadable
        toks.append((tk[0], tk[1], tk[2], pend))
        pend = (pend[0], "b") if pend and pend[1] == "w" else None
    return toks

def cands(board, side, tk):
    """Legal moves the token can stand for: (kind, move, guessed)."""
    caps = E.all_captures(board, side); CE = E.CE
    if tk[0] == "q":
        if caps: return []
        qm = E.quiet_moves(board, side)
        c = [(a, z) for a, z in qm if a[0] == tk[1] and z == tk[2]]
        c += [(a, z) for a, z in qm if CE(a[0]) == CE(tk[1]) and CE(z) == CE(tk[2]) and (a, z) not in c]   # c and e are often swapped: try the exact reading first, then the other
        return [("q", x, 0) for x in c]
    if not caps: return []
    if tk[2]:
        c = [c for c in caps if c[0][0].startswith(tk[1]) and c[0][-1] == tk[2][-1]]
        c += [x for x in caps if CE(x[0][0]).startswith(CE(tk[1])) and CE(x[0][-1]) == CE(tk[2][-1]) and x not in c]
        if c: return [("x", x, 0) for x in c]
    # the text is damaged; captures are forced, so the position may still settle which one was printed
    if len({tuple(c[0]) for c in caps}) == 1: return [("x", caps[0], 1)]
    c = [c for c in caps if (tk[1] and CE(c[0][0][0]) == CE(tk[1][0])) or (tk[2] and CE(c[0][-1]) == CE(tk[2][-1]))]
    if len({tuple(x[0]) for x in c}) == 1: return [("x", c[0], 1)]
    return []

def replay(pos, toks):
    if not toks: return {"ok": False, "line": [], "at": 0, "of": 0, "why": "no moves in the text", "side": "w", "guessed": 0, "skipped": 0}
    first = toks[0][3] or (1, "w")
    later = [set() for _ in toks]
    seen = set()
    for i in range(len(toks) - 1, -1, -1):
        later[i] = set(seen)
        if toks[i][3]: seen.add(toks[i][3])
    best = {"end": False, "line": [], "fail": 0, "why": "", "guessed": 0, "skipped": 0}
    budget = [20000]
    def better(end, line, guessed):
        return (end, len(line), -guessed) > (best["end"], len(best["line"]), -best["guessed"])
    def go(i, board, side, exp, line, guessed, skipped):
        if budget[0] <= 0 or (best["end"] and best["guessed"] == 0): return
        budget[0] -= 1
        if i == len(toks):
            if better(True, line, guessed): best.update(end=True, line=line, guessed=guessed, skipped=skipped, why="")
            return
        tk = toks[i]; ann = tk[3]
        off = ann is not None and ann != exp
        steps = []
        def play():
            cs = cands(board, side, tk)
            if not cs and not off and better(False, line, guessed):
                best.update(end=False, line=line, guessed=guessed, skipped=skipped, fail=i, why="capture not legal" if tk[0] == "x" else "move not legal")
            for kind, mv, g in cs:
                g += 1 if off else 0      # played although its number does not fit: the number was misread
                if guessed + g > 2: continue
                nb = E.apply_quiet(board, mv[0], mv[1]) if kind == "q" else E.apply_capture(board, mv)
                txt = mv[0] + "-" + mv[1] if kind == "q" else ":".join(mv[0])
                go(i + 1, nb, "b" if side == "w" else "w", (exp[0], "b") if exp[1] == "w" else (exp[0] + 1, "w"), line + [txt], guessed + g, skipped)
        def skip(): go(i + 1, board, side, exp, line, guessed, skipped + 1)
        if off: skip(); play()
        else:
            play()
            if ann is not None and ann in later[i]: skip()   # the same move number comes again: this one may belong to a variation
    go(0, dict(pos), first[1], first, [], 0, 0)
    ok = best["end"] and best["guessed"] <= 2 and (len(best["line"]) >= 3 or len(best["line"]) == len(toks))
    return {"ok": bool(ok), "line": best["line"], "at": len(best["line"]), "of": len(toks), "why": "" if ok else (best["why"] or "line too short to trust"), "side": first[1], "guessed": best["guessed"], "skipped": best["skipped"]}

def proven(pos, line, side):
    """Squares of the starting position whose content the played line proves: movers, captured pieces, squares moved onto."""
    board = dict(pos); orig = {s: s for s in pos}; out = {}
    for mv in line:
        if "-" in mv:
            a, z = mv.split("-"); path = [a, z]; taken = ()
            nb = E.apply_quiet(board, a, z)
        else:
            path = mv.split(":")
            c = next(c for c in E.captures_from(board, path[0]) if c[0] == path)
            taken = c[1]; nb = E.apply_capture(board, c)
        if path[0] in orig: out[orig[path[0]]] = pos[orig[path[0]]]
        for t in taken:
            if t in orig: out[orig[t]] = pos[orig[t]]
        for s in path[1:]:
            if s not in pos and s not in out: out[s] = ""
        o = orig.pop(path[0], None)
        for t in taken: orig.pop(t, None)
        if o: orig[path[-1]] = o
        board = nb
    return out
