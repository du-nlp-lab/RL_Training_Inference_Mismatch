"""Equation figures as live KaTeX for the website.

The notebook shows each equation figure as a picture (figures/src/*.tex → svg/png). The website shows the same
TeX as text: this module reads a figure's TikZ source and returns

  main   the equation, with every coloured brace (\\ub, \\ob, \\ubc, \\obc from figures/preamble.tex) wrapped in
         \\htmlData{eq-part=N, eq-color=C}{…} and its label in \\htmlData{eq-label=N}{…}, and every
         \\tikzmarknode{name}{…} as \\htmlData{eq-mark=name}{…}, so the page can highlight them;
  plain  the same equation with the braces and labels removed (used to check nothing else changed);
  defs   the dashed definition boxes (\\node[defbox, …]) with the term each one points at, and their labels;
  parts  the coloured braces in order.

Only the constructs these figures use are understood. Anything else makes convert() return None, and the
website keeps the picture for that figure (build.py reports it). Colours stay names (learner, sampler, …);
after KaTeX has rendered them, css_colors() turns them into CSS variables so the theme decides the shades.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

COLOR_NAMES = ("learner", "sampler", "old", "defn", "bad", "score", "signal", "tip", "black")
KATEX_COLORS = {c: f"var(--eq-{c})" for c in COLOR_NAMES} | {"black": "var(--eq-ink)"}
MACROS = {
    r"\pL": r"{\color{learner}\pi_{\text{learner}}}",
    r"\pS": r"{\color{sampler}\pi_{\text{sampler}}}",
    r"\pO": r"{\color{old}\pi_{\text{old}}}",
}
BRACES = {"ub": ("under", False), "ob": ("over", False), "ubc": ("under", True), "obc": ("over", True)}
MACRO = re.compile(r"\\(ubc|obc|ub|ob|tikzmarknode)(?![A-Za-z])")


@dataclass
class Part:
    n: int
    color: str
    label: str


@dataclass
class Def:
    tex: str
    color: str
    side: str           # "above" | "below"
    target: str         # the \tikzmarknode name it points at
    label: str | None = None
    name: str = ""


@dataclass
class EqFig:
    main: str
    plain: str
    defs: list[Def] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)


class Unknown(Exception):
    """A construct this converter does not handle."""


def group(s: str, i: int) -> tuple[str, int]:
    """s[i] must be '{': return (the text inside the matching braces, the index after the closing brace)."""
    if i >= len(s) or s[i] != "{":
        raise Unknown(f"expected {{ at {s[i:i + 20]!r}")
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise Unknown("unbalanced braces")


OVER_GAP = r"\rule[-1em]{0pt}{1em}"   # depth under an over-label: lifts it clear of sums' upper limits


def label_tex(label: str) -> str:
    lines = [ln.strip() for ln in re.split(r"\\\\", label)]
    if len(lines) == 1:
        return rf"\text{{\scriptsize {lines[0]}}}"
    return r"\begin{array}{c}" + r"\\".join(rf"\text{{\scriptsize {ln}}}" for ln in lines) + r"\end{array}"


def expand(tex: str, parts: list[Part], marks: set[str], plain: bool) -> str:
    out, i = [], 0
    while True:
        m = MACRO.search(tex, i)
        if not m:
            out.append(tex[i:])
            return "".join(out)
        out.append(tex[i:m.start()])
        name, j = m.group(1), m.end()
        if name == "tikzmarknode":
            mark, j = group(tex, j)
            body, j = group(tex, j)
            marks.add(mark)
            inner = expand(body, parts, marks, plain)
            out.append(inner if plain else rf"\htmlData{{eq-mark={mark}}}{{{inner}}}")
        else:
            color, j = group(tex, j)
            body, j = group(tex, j)
            label, j = group(tex, j)
            if color not in KATEX_COLORS:
                raise Unknown(f"colour {color}")
            part = Part(0, color, label)
            if not plain:
                parts.append(part)
                part.n = len(parts)
            inner = expand(body, parts, marks, plain)
            if plain:
                out.append(inner)
            else:
                where, coloured = BRACES[name]
                expr = inner if coloured else rf"{{\color{{black}}{inner}}}"
                script = "_" if where == "under" else "^"
                lab = rf"\htmlData{{eq-label={part.n}}}{{{label_tex(label)}}}"
                if where == "over":
                    lab += OVER_GAP
                out.append(rf"\htmlData{{eq-part={part.n}, eq-color={color}}}"
                           rf"{{{{\color{{{color}}}\{where}brace{{{expr}}}{script}{{\mathclap{{{lab}}}}}}}}}")
        i = j


def statements(body: str) -> list[str]:
    """Split a tikzpicture body at ';' outside braces."""
    out, depth, start, j = [], 0, 0, 0
    while j < len(body):
        c = body[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == ";" and depth == 0:
            out.append(body[start:j].strip())
            start = j + 1
        j += 1
    if body[start:].strip():
        raise Unknown("trailing text")
    return [s for s in out if s]


def math_of(node_text: str) -> str:
    t = node_text.strip()
    if not (t.startswith("$") and t.endswith("$")):
        raise Unknown("node is not math")
    return re.sub(r"^\\displaystyle\s*", "", t[1:-1].strip())


def convert(src: str) -> EqFig | None:
    try:
        return _convert(src)
    except Unknown:
        return None


def _convert(src: str) -> EqFig:
    src = re.sub(r"(?<!\\)%[^\n]*", "", src)
    m = re.search(r"\\begin\{tikzpicture\}(\[[^\]]*\])?(.*)\\end\{tikzpicture\}", src, re.S)
    if not m:
        raise Unknown("no tikzpicture")
    main_tex, defs, labels, links = None, {}, [], []
    for st in statements(m.group(2)):
        nm = re.match(r"\\node\[([^\]]*)\]\s*(?:\((\w+)\))?\s*(?=\{)", st)
        if nm:
            opts, name = nm.group(1), nm.group(2)
            text, end = group(st, nm.end())
            if st[end:].strip():
                raise Unknown("node with trailing text")
            if name == "eq" and opts.strip() == "inner sep=0":
                main_tex = math_of(text)
            elif "defbox" in opts.split(",")[0] and name:
                side = re.search(r"\b(above|below)\s*=", opts)
                color = re.search(r"\bdraw\s*=\s*(\w+)", opts)
                if not side:
                    raise Unknown("defbox without side")
                defs[name] = Def(math_of(text), color.group(1) if color else "defn", side.group(1), "", None, name)
            else:
                lm = re.fullmatch(r"\s*(\w+)\s*,\s*(above|below)\s*=\s*[\d.]+pt\s+of\s+(\w+)\s*", opts)
                if not lm:
                    raise Unknown(f"node {opts}")
                labels.append((lm.group(3), re.sub(r"^\\normalsize\s*", "", text.strip())))
            continue
        if re.match(r"\\draw\[[^\]]*\blink\b", st):
            links.append(st[st.index("]") + 1:])
            continue
        raise Unknown(f"statement {st[:30]}")
    if main_tex is None:
        raise Unknown("no equation node")

    parts: list[Part] = []
    marks: set[str] = set()
    main = expand(main_tex, parts, marks, plain=False)
    plain = expand(main_tex, [], set(), plain=True)
    for box, text in labels:
        if box not in defs:
            raise Unknown(f"label of unknown node {box}")
        defs[box].label = text
    for link in links:
        words = set(re.findall(r"[A-Za-z]\w*", link))
        boxes, targets = words & defs.keys(), words & marks
        if len(boxes) != 1 or len(targets) != 1:
            raise Unknown(f"link {link}")
        defs[boxes.pop()].target = targets.pop()
    if any(not d.target for d in defs.values()):
        raise Unknown("definition box without a link")
    return EqFig(main=main, plain=plain, defs=list(defs.values()), parts=parts)


def css_colors(html: str) -> str:
    """KaTeX writes \\color{learner} as style="color:learner": point the named colours at CSS variables."""
    return re.sub(r"color:(%s)(?=[;\"])" % "|".join(COLOR_NAMES), lambda m: "color:" + KATEX_COLORS[m.group(1)], html)


def marked_main(src: str) -> str | None:
    """Only the equation node of a figure, with its marks and braces (for the hand-made figures, whose other
    nodes are rebuilt in HTML)."""
    try:
        src = re.sub(r"(?<!\\)%[^\n]*", "", src)
        m = re.search(r"\\node\[inner sep=0\]\s*\(eq\)\s*(?=\{)", src)
        if not m:
            return None
        text, _ = group(src, m.end())
        return expand(math_of(text), [], set(), plain=False)
    except Unknown:
        return None


def _split_top(s: str, sep: re.Pattern) -> list[str]:
    """Split s at matches of sep that are outside braces."""
    out, depth, start, j = [], 0, 0, 0
    while j < len(s):
        m = sep.match(s, j) if depth == 0 else None
        if m:
            out.append(s[start:j])
            start = j = m.end()
            continue
        c = s[j]
        if c == "\\":
            j += 2
            continue
        depth += (c == "{") - (c == "}")
        j += 1
    out.append(s[start:])
    return out


def array_rows(main: str) -> list[tuple[str, str]] | None:
    """A two-column array of '\\text{heading:} & equation' rows (Fig. "where the tokens come from") as
    [(heading, equation)], so the website can show the rows side by side; None for any other shape."""
    m = re.fullmatch(r"\\begin\{array\}\{\w+\}(.*)\\end\{array\}", main.strip(), re.S)
    if not m:
        return None
    rows = []
    for row in _split_top(m.group(1), re.compile(r"\\\\(\[[^\]]*\])?")):
        if not row.strip():
            continue
        cells = _split_top(row, re.compile("&"))
        head = re.fullmatch(r"\s*\\text\{([^{}]*)\}(?:\s*\\q?quad)*\s*", cells[0]) if len(cells) == 2 else None
        if not head:
            return None
        rows.append((head.group(1).strip().rstrip(":").strip(), cells[1].strip()))
    return rows or None


def aligned_rows(main: str) -> list[str] | None:
    """The lines of an aligned block (Fig. "why the mismatch matters"), each a whole equation without its '&',
    so the website can show them side by side; None for any other shape."""
    m = re.fullmatch(r"\\begin\{aligned\}(.*)\\end\{aligned\}", main.strip(), re.S)
    if not m:
        return None
    rows = ["".join(_split_top(row, re.compile("&"))).strip()
            for row in _split_top(m.group(1), re.compile(r"\\\\(\[[^\]]*\])?"))]
    return [r for r in rows if r] or None
