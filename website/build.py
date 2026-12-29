#!/usr/bin/env python3
"""Build the website from the notebook.

    training_inference_mismatch.ipynb ─┐
    figures/svg/*.svg, captions.yaml  ─┼──▶  docs/index.html (+ assets)   ← published by GitHub Actions
    site.yaml, website/templates, css ─┘

The notebook is the single source of the page: its title block, every markdown cell, code cell and saved
output become the page, in order. Edit the notebook (or the figures, captions, site.yaml, CSS) and rebuild.

Usage:
    python website/build.py            # build once
    python website/build.py --strict   # build, and fail on problems (missing outputs/figures, broken math or links)
    python website/build.py --serve    # build, rebuild on every change (figures too), serve with live reload

Cell tags (Jupyter: View → Cell Toolbar → Tags) control what appears on the page:
    remove-cell     the cell is not on the page          remove-input   only the outputs are shown
    remove-output   only the code is shown               hide-input     code folded (click to open)
    hide-output     outputs folded                       show-input     never fold this code cell
A cell's metadata key "alt" sets the alt text of the plots it produces.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

import eqfig
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
FIG_DIR = ROOT / "figures"
FIG_ENV = Environment(loader=FileSystemLoader(WEB / "templates"), autoescape=False)   # equation figure layouts
KATEX_JS = WEB / "static" / "vendor" / "katex" / "katex.min.js"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
PLACEHOLDER = re.compile(r"KXMATH(\d{6})Q")
LANG_NAMES = {"bibtex": "BibTeX", "python": "Python", "bash": "Bash", "yaml": "YAML", "json": "JSON", "text": "Text"}
INTRO_LABEL = "Introduction"          # the sidebar group for the ### headings of cells tagged outline-intro
RESERVED_IDS = {"top", "content", "sidebar", "toc", "legend"}
PLACEHOLDER_HINTS = ("YOUR-USER", "Your Name")   # values in site.yaml that are not filled in yet


# ───────────────────────────── configuration ─────────────────────────────
def load_config() -> dict:
    cfg = yaml.safe_load((ROOT / "site.yaml").read_text(encoding="utf-8")) or {}
    page = {"toc_levels": [1, 2], "number_figures": True, "collapse_code_over": 40, "show_code": True,
            "max_output_lines": 60, "figure_scale": 1.15, "figure_note": ""}
    page.update(cfg.get("page") or {})
    cfg["page"] = page
    cfg.setdefault("notebook", "training_inference_mismatch.ipynb")
    cfg.setdefault("output_dir", "docs")
    cfg["links"] = dict(cfg.get("links") or {})
    cfg["legend"] = cfg.get("legend") or []
    cfg["authors"] = cfg.get("authors") or []
    return cfg


def load_captions() -> dict:
    path = FIG_DIR / "captions.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def text_of(x) -> str:
    return "".join(x) if isinstance(x, list) else (x or "")


# ───────────────────────────── math ─────────────────────────────
CHART_MIME = "application/vnd.tim.plot+json"      # written by website/plot_export.py


class MathRenderer:
    """Collects TeX snippets, renders them all in one KaTeX call (Node + the vendored KaTeX), substitutes them back.

    Without Node, math is left as \\( \\) / \\[ \\] and rendered in the browser by the same vendored KaTeX.
    """

    def __init__(self) -> None:
        self.items: list[tuple[str, bool, bool]] = []   # (tex, display, trusted: an equation figure)
        self.errors: list[str] = []
        self._rendered: list[str] | None = None
        self.server_side = shutil.which("node") is not None and KATEX_JS.exists()

    def placeholder(self, tex: str, display: bool, trusted: bool = False) -> str:
        """trusted: TeX this repository wrote for an equation figure (website/eqfig.py). Only those may use
        \\htmlData / \\htmlClass and the figure macros (\\pL, \\pS, \\pO); notebook math may not."""
        self.items.append((tex.strip(), display, trusted))
        self._rendered = None
        return f"KXMATH{len(self.items) - 1:06d}Q"

    def tex_of(self, s: str) -> str:
        """Placeholders → their TeX source (for attributes, slugs, plain text)."""
        return PLACEHOLDER.sub(lambda m: self.items[int(m.group(1))][0], s)

    def extract(self, text: str) -> str:
        """Replace $…$, $$…$$, \\(…\\) and \\[…\\] by placeholders.

        Left untouched: fenced code, inline code, HTML comments, autolinks <http…> and link destinations ](…).
        Inline $…$: no space right after the opening $, and the closing $ is not followed by a digit
        (so "$5 and $10" is not math). A space before the closing $ is allowed, as in Jupyter.
        """
        out: list[str] = []
        i, n = 0, len(text)
        at_line_start = True
        while i < n:
            c = text[i]
            if at_line_start:                                     # fenced code block
                m = re.match(r"( {0,3})(`{3,}|~{3,})[^\n]*\n", text[i:])
                if m:
                    fence = m.group(2)
                    end = re.search(rf"\n {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*(\n|$)",
                                    text[i + m.end() - 1:])
                    stop = n if end is None else i + m.end() - 1 + end.end()
                    out.append(text[i:stop]); i = stop; at_line_start = True
                    continue
            if text.startswith("<!--", i):                         # HTML comment
                end = text.find("-->", i)
                stop = n if end == -1 else end + 3
                out.append(text[i:stop]); i = stop; at_line_start = False
                continue
            m = re.match(r"<[a-zA-Z][a-zA-Z0-9+.-]*:[^\s<>]*>", text[i:])   # autolink
            if m:
                out.append(m.group(0)); i += m.end(); at_line_start = False
                continue
            if text.startswith("](", i):                           # link / image destination
                end = text.find(")", i)
                stop = n if end == -1 else end + 1
                out.append(text[i:stop]); i = stop; at_line_start = False
                continue
            if text.startswith("\\[", i) or text.startswith("\\(", i):   # \[ … \]  and  \( … \)
                close = "\\]" if text[i + 1] == "[" else "\\)"
                end = text.find(close, i + 2)
                if end != -1:
                    out.append(self.placeholder(text[i + 2:end], close == "\\]")); i = end + 2
                    at_line_start = False
                    continue
            if c == "\\" and i + 1 < n:                            # escaped character, e.g. \$
                out.append(text[i:i + 2]); i += 2; at_line_start = False
                continue
            if c == "`":                                           # inline code span
                run = re.match(r"`+", text[i:]).group(0)
                end = text.find(run, i + len(run))
                stop = i + len(run) if end == -1 else end + len(run)
                out.append(text[i:stop]); i = stop; at_line_start = False
                continue
            if text.startswith("$$", i):                           # display math
                end = text.find("$$", i + 2)
                if end != -1:
                    out.append(self.placeholder(text[i + 2:end], True)); i = end + 2; at_line_start = False
                    continue
                self.errors.append(f"unclosed $$ near: {text[i:i + 50]!r}")
                out.append("$$"); i += 2; at_line_start = False
                continue
            if c == "$" and i + 1 < n and not text[i + 1].isspace():   # inline math
                j = i + 1
                while j < n:
                    if text[j] == "\\":
                        j += 2; continue
                    if text[j] == "$" or text.startswith("\n\n", j):
                        break
                    j += 1
                if j < n and text[j] == "$" and j > i + 1 and not (j + 1 < n and text[j + 1].isdigit()):
                    out.append(self.placeholder(text[i + 1:j], False)); i = j + 1; at_line_start = False
                    continue
            out.append(c)
            at_line_start = c == "\n"
            i += 1
        return "".join(out)

    def render_all(self) -> list[str]:
        if not self.items:
            return []
        if not self.server_side:
            return [html.escape(("\\[" + t + "\\]") if d else ("\\(" + t + "\\)")) for t, d, _ in self.items]
        payload = json.dumps([{"tex": t if tr else color_policies(t), "display": d, "trust": tr,
                               "macros": eqfig.MACROS if tr else {}} for t, d, tr in self.items])
        env = dict(os.environ, KATEX_JS=str(KATEX_JS))
        r = subprocess.run(["node", str(WEB / "katex_render.cjs")], input=payload, text=True, encoding="utf-8",
                           capture_output=True, env=env)
        if r.returncode != 0:
            raise RuntimeError("KaTeX rendering failed (website/katex_render.cjs):\n" + r.stderr)
        results = json.loads(r.stdout)
        for (tex, _, _), res in zip(self.items, results):
            if res["error"]:
                self.errors.append(f"{res['error']}  in  {tex[:80]}")
        return [eqfig.css_colors(res["html"]) for res in results]

    def substitute(self, s: str) -> str:
        if self._rendered is None:
            self._rendered = self.render_all()
        return PLACEHOLDER.sub(lambda m: self._rendered[int(m.group(1))], s)


POLICY = re.compile(r"\\pi_\{(\\(?:text|mathrm)\{(trainer|sampler|old)\})\}")
POLICY_COLOR = {"trainer": "\\color{learner}", "sampler": "\\color{sampler}", "old": ""}


def color_policies(tex: str) -> str:
    """Notebook math, as in the figures (eqfig.MACROS): pi is bold and black; the subscript trainer is blue and
    sampler orange (old stays black). The colour is a name; eqfig.css_colors points it at the theme's CSS
    variable, so dark mode has its own shade."""
    return POLICY.sub(lambda m: "\\boldsymbol{\\pi}_{%s%s}" % (POLICY_COLOR[m.group(2)], m.group(1)), tex)


# ───────────────────────────── page ─────────────────────────────
MD = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable(["table", "strikethrough"])
FORMATTER = HtmlFormatter(nowrap=True)
LEXER = PythonLexer()


@dataclass
class Page:
    cfg: dict
    out: Path
    math: MathRenderer = field(default_factory=MathRenderer)
    captions: dict = field(default_factory=load_captions)
    n_figures: int = 0
    n_outputs: int = 0
    n_charts: int = 0                                     # plots redrawn with Plotly on the page
    used_figures: set = field(default_factory=set)
    problems: list[str] = field(default_factory=list)    # fail --strict
    notices: list[str] = field(default_factory=list)     # printed, never fatal
    section: str = ""                                     # current h1/h2 heading (for alt texts)
    subsection: str = ""                                  # current h3/h4 heading

    # markdown ─────────────────────────────
    def markdown(self, src: str, attachments: dict | None = None, where: str = "") -> str:
        out = MD.render(self.math.extract(src))
        for level, inner in re.findall(r"<h([1-4])[^>]*>(.*?)</h[1-4]>", out, flags=re.S):
            text = re.sub(r"<[^>]+>", "", self.math.tex_of(inner)).strip()
            if level in "12":
                self.section, self.subsection = text, ""
            else:
                self.subsection = text
        if attachments:
            out = self.write_attachments(out, attachments, where)
        return out

    def write_attachments(self, out: str, attachments: dict, where: str) -> str:
        def repl(m: re.Match) -> str:
            name = m.group(1)
            if (FIG_DIR / "svg" / f"{Path(name).stem}.svg").exists():
                return m.group(0)                       # equation figure: handled by figure()
            data = attachments.get(name, {})
            mime = next((k for k in data if k.startswith("image/")), None)
            if mime is None:
                self.problems.append(f"{where}: attachment {name} is missing")
                return m.group(0)
            raw = base64.b64decode(text_of(data[mime]))
            fname = f"att-{hashlib.sha1(raw).hexdigest()[:10]}{Path(name).suffix or '.png'}"
            (self.out / "assets" / "outputs" / fname).write_bytes(raw)
            return f'src="assets/outputs/{fname}" data-attachment="{html.escape(name)}"'
        return re.sub(r'src="attachment:([^"]+)"', repl, out)

    # code ─────────────────────────────
    def code_cell(self, cell: dict, index: int) -> str:
        meta = cell.get("metadata", {})
        tags = set(meta.get("tags", []))
        if "remove-cell" in tags:
            return ""
        src = text_of(cell.get("source")).rstrip()
        cid = re.sub(r"[^\w-]", "", str(cell.get("id") or index))
        parts = []
        if src and "remove-input" not in tags:
            n_lines = src.count("\n") + 1
            limit = self.cfg["page"]["collapse_code_over"]
            folded = "hide-input" in tags or (limit and n_lines > limit and "show-input" not in tags)
            first = src.splitlines()[0].strip()
            lines = f"{n_lines} line{'s' if n_lines != 1 else ''}"
            summary = html.escape(first[1:].strip()) if first.startswith("#") else ""   # line count is shown next to it
            code = (f'<div class="code-block"><button class="copy-btn" type="button" aria-label="Copy code">Copy</button>'
                    f'<pre class="highlight"><code>{code_lines(src)}</code></pre></div>')
            if folded:
                code = (f'<details class="code-fold"><summary><span class="fold-label">Show code</span>'
                        f'<span class="fold-summary">{summary}</span><span class="fold-lines">{lines}</span>'
                        f'</summary>{code}</details>')
            parts.append(f'<div class="cell-input">{code}</div>')
        has_outputs = bool(cell.get("outputs"))
        if src and not has_outputs and "remove-output" not in tags and cell.get("execution_count") is None:
            self.problems.append(f"cell {index}: never executed / saved without outputs")
        if has_outputs and "remove-output" not in tags:
            where = " › ".join(x for x in (self.section, self.subsection) if x)
            alt = meta.get("alt") or (f"Plot from {plain_tex(where)}" if where else "Plot produced by the code above")
            self.own_alt = bool(meta.get("alt"))
            outs = "".join(self.output(o, index, alt) for o in cell["outputs"])
            if outs:
                if "hide-output" in tags:
                    outs = f'<details class="output-fold"><summary>Show output</summary>{outs}</details>'
                parts.append(f'<div class="cell-output">{outs}</div>')
        return f'<div class="cell code-cell" id="cell-{cid}">{"".join(parts)}</div>' if parts else ""

    def save_asset(self, raw: bytes, ext: str) -> str:
        name = f"out-{hashlib.sha1(raw).hexdigest()[:12]}{ext}"     # content-addressed: safe with caching
        (self.out / "assets" / "outputs" / name).write_bytes(raw)
        return f"assets/outputs/{name}"

    def image_tag(self, raw: bytes, ext: str, alt: str) -> str:
        src = self.save_asset(raw, ext)
        size = ""
        try:
            from io import BytesIO

            from PIL import Image
            w, h = Image.open(BytesIO(raw)).size
            size = f' width="{w}" height="{h}"'
        except Exception:
            pass
        self.n_outputs += 1
        return (f'<figure class="output output-image"><img src="{src}" alt="{html.escape(alt)}"{size} '
                f'loading="lazy" decoding="async"></figure>')

    def chart_tag(self, raw: bytes, spec, alt: str) -> str:
        """A plot saved by website/plot_export.py: the PNG (shown without JavaScript) plus the data to redraw it."""
        if isinstance(spec, str):
            spec = json.loads(spec)
        if not getattr(self, "own_alt", False):      # say what the chart shows: its titles, as plain text
            titles = [plain_html(a.get("title", "")) for a in spec.get("axes", []) if a.get("title")]
            if titles:
                alt = "Chart: " + "; ".join(titles)
        img = self.image_tag(raw, ".png", alt)
        payload = json.dumps(spec, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        self.n_charts += 1
        return img.replace('<figure class="output output-image">',
                           '<figure class="output output-image output-chart">', 1).replace(
            "</figure>", f'<script type="application/json" class="chart-spec">{payload}</script></figure>', 1)

    def output(self, o: dict, cell: int, alt: str) -> str:
        kind = o.get("output_type")
        if kind == "stream":
            text = text_of(o.get("text"))
            if "numpy-shim" in text:
                self.problems.append(f"cell {cell}: the saved outputs come from a sandbox stand-in for PyTorch; "
                                     "re-run the notebook with real PyTorch (`make run`) before publishing")
            return self.text_output(text, "stream stderr" if o.get("name") == "stderr" else "stream")
        if kind == "error":
            tb = ANSI.sub("", "\n".join(o.get("traceback", [])))
            self.notices.append(f"cell {cell}: the saved output is an error ({o.get('ename', '')})")
            return f'<pre class="output error">{html.escape(tb)}</pre>'
        data = o.get("data", {})
        if "image/png" in data and CHART_MIME in data:
            return self.chart_tag(base64.b64decode(text_of(data["image/png"])), data[CHART_MIME], alt)
        if "image/png" in data:
            return self.image_tag(base64.b64decode(text_of(data["image/png"])), ".png", alt)
        if "image/jpeg" in data:
            return self.image_tag(base64.b64decode(text_of(data["image/jpeg"])), ".jpg", alt)
        if "image/svg+xml" in data:
            src = self.save_asset(text_of(data["image/svg+xml"]).encode(), ".svg")
            self.n_outputs += 1
            return f'<figure class="output output-image"><img src="{src}" alt="{html.escape(alt)}" loading="lazy"></figure>'
        if "text/html" in data:
            return f'<div class="output output-html">{text_of(data["text/html"])}</div>'
        if "text/markdown" in data:
            return f'<div class="output output-md">{self.markdown(text_of(data["text/markdown"]))}</div>'
        if "text/latex" in data:
            tex = text_of(data["text/latex"]).strip().strip("$")
            return f'<div class="output output-md">{self.math.placeholder(tex, True)}</div>'
        if "text/plain" in data:
            if any(k.startswith("application/vnd.jupyter.widget") for k in data):
                self.notices.append(f"cell {cell}: interactive widget shown as text (widgets are not supported)")
            return self.text_output(text_of(data["text/plain"]), "result")
        if data:
            self.problems.append(f"cell {cell}: unsupported output type {sorted(data)}")
        return ""

    def text_output(self, text: str, kind: str) -> str:
        text = ANSI.sub("", text).rstrip("\n")
        if not text.strip():
            return ""
        block = f'<pre class="output {kind}">{html.escape(text)}</pre>'
        limit = self.cfg["page"]["max_output_lines"]
        n = text.count("\n") + 1
        if limit and n > limit:
            block = f'<details class="output-fold"><summary>Show output ({n} lines)</summary>{block}</details>'
        return block

    # figures ─────────────────────────────
    def figure(self, img, soup: BeautifulSoup, hero: bool = False) -> None:
        """Turn a markdown image that points at an equation figure into a numbered, captioned figure: live math
        (website/eqfig.py) when the figure source converts, else the picture. In the hero block at the top the same
        figure is shown again with no number and no caption, so the numbering of the text is unchanged."""
        stem = Path(img.get("src", "").removeprefix("attachment:")).stem
        svg = FIG_DIR / "svg" / f"{stem}.svg"
        if hero:
            alt = self.math.tex_of(img.get("alt", ""))
            live = self.live_figure(stem) if self.math.server_side else None
            inner = live if live is not None else (f'<img src="assets/figures/{stem}.svg" alt="{html.escape(alt)}" '
                                                   f'decoding="async">')
            fig = BeautifulSoup(f'<figure class="eq-figure{" eq-live" if live is not None else ""}" id="hero-{stem}" '
                                f'aria-label="{html.escape(alt)}">{inner}</figure>', "html.parser").figure
            img.replace_with(fig)
            hoist_out_of_paragraph(fig, soup)
            self.used_figures.add(stem)
            return
        self.n_figures += 1
        self.used_figures.add(stem)
        alt = self.math.tex_of(img.get("alt", ""))
        caption_md = self.captions.get(stem)
        if caption_md is None:
            self.notices.append(f"figure {stem}: no caption in figures/captions.yaml (using the alt text)")
            caption_md = alt
        caption_html = MD.renderInline(self.math.extract(caption_md)) if caption_md else ""
        number = f'<span class="fig-num">Figure {self.n_figures}.</span> ' if self.cfg["page"]["number_figures"] else ""
        live = self.live_figure(stem) if self.math.server_side else None
        if live is not None:
            fig = BeautifulSoup(
                f'<figure class="eq-figure eq-live" id="fig-{stem}" aria-label="{html.escape(alt)}">{live}'
                f'<figcaption>{number}{caption_html}</figcaption></figure>', "html.parser").figure
            img.replace_with(fig)
            hoist_out_of_paragraph(fig, soup)
            return
        size = ""
        m = re.search(r'<svg[^>]*\swidth="([\d.]+)pt"[^>]*\sheight="([\d.]+)pt"', svg.read_text(encoding="utf-8")[:800])
        if m:   # natural size: 1pt = 4/3 px, scaled so the figure labels read at about body size
            k = 4 / 3 * float(self.cfg["page"]["figure_scale"])
            w, h = float(m.group(1)) * k, float(m.group(2)) * k
            size = f' width="{w:.0f}" height="{h:.0f}" style="--w:{w:.0f}px"'
        note = self.cfg["page"].get("figure_note") or ""
        note_html = f'<span class="fig-note">{MD.renderInline(self.math.extract(note))}</span>' if note else ""
        fig = BeautifulSoup(
            f'<figure class="eq-figure{" has-note" if note else ""}" id="fig-{stem}">'
            f'<button class="zoom" type="button" aria-label="Enlarge figure {self.n_figures}: {html.escape(alt)}">'
            f'{note_html}<span class="zoom-frame"><img src="assets/figures/{stem}.svg" alt="{html.escape(alt)}"{size} '
            f'loading="lazy" decoding="async"></span>'
            f'<span class="zoom-hint" aria-hidden="true">Tap to enlarge</span></button>'
            f'<figcaption>{number}{caption_html}</figcaption></figure>', "html.parser").figure
        img.replace_with(fig)
        hoist_out_of_paragraph(fig, soup)

    def live_figure(self, stem: str) -> str | None:
        """The inside of a live equation figure (math as trusted placeholders), or None to keep the picture."""
        src_path = FIG_DIR / "src" / f"{stem}.tex"
        if not src_path.exists():
            self.problems.append(f"figure {stem}: no figures/src/{stem}.tex, so the website shows the picture")
            return None
        src = src_path.read_text(encoding="utf-8")
        ph = lambda tex, display=False: self.math.placeholder(tex, display, trusted=True)  # noqa: E731
        if (WEB / "templates" / "figures" / f"{stem}.html.j2").exists():      # hand-made layout, same equation
            main = eqfig.marked_main(src)                                    # None for a pure diagram (04a)
            cols = eqfig.columns(main) if main else None
            return FIG_ENV.get_template(f"figures/{stem}.html.j2").render(eq=ph(main, True) if main and not cols else "",
                                                                          cols=cols or [], m=ph)   # cols: shown per column
        fig = eqfig.convert(src)
        if fig is None:
            self.problems.append(f"figure {stem}: website/eqfig.py could not turn figures/src/{stem}.tex into live "
                                 f"math (an unknown TikZ construct); the website shows the picture")
            return None

        def box(d: eqfig.Def) -> str:
            label = (f'<div class="eq-def-label">{MD.renderInline(self.math.extract(d.label))}</div>'
                     if d.label else "")
            pieces = [t.strip() for t in eqfig._split_top(d.tex, re.compile(r"\\qquad(?![A-Za-z])")) if t.strip()]
            math_ = "".join(f'<div class="eq-def-math">{ph(t, True)}</div>' for t in pieces)   # \qquad: may wrap
            if len(pieces) > 1:
                math_ = f'<div class="eq-def-maths">{math_}</div>'
            inner = label + math_ if d.side == "above" else math_ + label
            return f'<div class="eq-def" data-eq-target="{d.target}" data-eq-color="{d.color}">{inner}</div>'

        above = "".join(box(d) for d in fig.defs if d.side == "above")
        below = "".join(box(d) for d in fig.defs if d.side == "below")
        return ('<div class="eq-stage">'
                + (f'<div class="eq-defs above">{above}</div>' if above else "")
                + f'<div class="eq-main">{ph(fig.main, True)}</div>'
                + (f'<div class="eq-defs below">{below}</div>' if below else "")
                + "</div>")


def code_lines(src: str) -> str:
    """Highlighted code, one block per source line, each carrying its indentation (--i) so that a wrapped
    line continues indented under itself instead of at column 0 (see .ln in site.css)."""
    out = []
    for raw, hl in zip(src.split("\n"), highlight(src, LEXER, FORMATTER).rstrip("\n").split("\n")):
        indent = len(raw) - len(raw.lstrip(" "))
        out.append(f'<span class="ln" style="--i:{indent}">{hl}</span>')
    return "".join(out)


def load_replaces() -> list:
    path = FIG_DIR / "replaces.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or []) if path.exists() else []


def figures_replace_equations(soup: BeautifulSoup, page: "Page") -> None:
    """Website only (figures/replaces.yaml): an equation figure takes the place of the displayed equation it
    annotates, and that equation is dropped, so the page shows each equation once. The notebook keeps both."""
    from bs4 import NavigableString
    for rule in load_replaces():
        stems, piece = rule.get("figures") or [], rule.get("equation") or ""
        figs = [soup.find("figure", id=f"fig-{s}") for s in stems]
        if not stems or not piece or any(f is None for f in figs):
            page.problems.append(f"figures/replaces.yaml: {stems}: figure not on the page (or rule incomplete)")
            continue
        hits = [i for i, (tex, display, trusted) in enumerate(page.math.items) if display and not trusted and piece in tex]
        if len(hits) != 1:
            page.problems.append(f"figures/replaces.yaml: {stems}: the equation matches {len(hits)} displayed "
                                 f"equations, not exactly one: {piece!r}")
            continue
        token = f"KXMATH{hits[0]:06d}Q"
        node = soup.find(string=lambda s: s is not None and token in s)
        if node is None:
            page.problems.append(f"figures/replaces.yaml: {stems}: equation not found in the page text")
            continue
        before, after = str(node).split(token, 1)
        cur = NavigableString(before)
        node.replace_with(cur)
        for fig in figs:
            cur.insert_after(fig.extract())
            cur = fig
        if after.strip():
            cur.insert_after(NavigableString(after))
        for fig in figs:
            hoist_out_of_paragraph(fig, soup)
    numbered = [f for f in soup.find_all("figure", class_="eq-figure") if not f.get("id", "").startswith("hero-")]
    for n, fig in enumerate(numbered, 1):                                      # keep numbers in page order
        num = fig.find("span", class_="fig-num")
        if num is not None:
            num.string = f"Figure {n}."
        btn = fig.find("button", class_="zoom")
        if btn is not None:
            btn["aria-label"] = re.sub(r"^Enlarge figure \d+", f"Enlarge figure {n}", btn.get("aria-label", ""))


MARKS = re.compile(r"([✓✔]|[✗✘])")


def color_marks(soup: BeautifulSoup) -> None:
    """✓ green and ✗ red in prose, tables and outputs (code itself is left alone)."""
    from bs4 import NavigableString
    for node in list(soup.find_all(string=MARKS)):
        if node.find_parent(["code", "script", "style"]) or node.find_parent("pre", class_="highlight"):
            continue
        parts = MARKS.split(str(node))
        new = []
        for part in parts:
            if not part:
                continue
            if MARKS.fullmatch(part):
                span = soup.new_tag("span", attrs={"class": "mark-yes" if part in "✓✔" else "mark-no"})
                span.string = part
                new.append(span)
            else:
                new.append(NavigableString(part))
        node.replace_with(*new)


def hoist_out_of_paragraph(el, soup: BeautifulSoup) -> None:
    """<figure> may not live inside <p>: split the paragraph around it and drop empty pieces."""
    p = el.find_parent("p")
    if p is None:
        return
    after = soup.new_tag("p")
    for sib in list(el.next_siblings):
        after.append(sib.extract())
    p.insert_after(el)
    el.insert_after(after)
    for piece in (p, after):
        if not piece.get_text(strip=True) and not piece.find(True):
            piece.decompose()


HEAD_NUM = {1: re.compile(r"^(Part\s+[0-9IVXL]+)\s*[—–-]\s*"),
            2: re.compile(r"^(\d+(?:\.\d+)*|[A-Z])\.?\s+"), 3: re.compile(r"^(\d+(?:\.\d+)+)\.?\s+")}


def plain_tex(s: str) -> str:
    """TeX in a short label as plain text: \\pi_{\\text{sampler}} -> π_sampler."""
    s = re.sub(r"\\(?:text|mathrm|mathbf|operatorname)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\([A-Za-z]+)", lambda m: GREEK.get(m.group(1), m.group(1)), s)
    s = re.sub(r"_\{([^{}]*)\}", r"_\1", s).replace("{", "").replace("}", "").replace("$", "")
    return re.sub(r"\s+", " ", s).strip()


def plain_html(s: str) -> str:
    """A chart title (HTML with <sub>, <b>) as plain text: π<sub>sampler</sub> -> π_sampler."""
    s = re.sub(r"<sub>(.*?)</sub>", r"_\1", s)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s))).strip()


GREEK = {"pi": "π", "rho": "ρ", "theta": "θ", "nabla": "∇", "mathcal": "", "tilde": "", "bar": "", "log": "log",
         "approx": "≈", "neq": "≠", "ne": "≠", "le": "≤", "ge": "≥", "to": "→", "times": "×", "cdot": "·"}


def number_heading(h, soup: BeautifulSoup) -> None:
    """Set a heading's leading number apart so it can be styled: "Part III — The fixes", "0.10 The tools", "6. IS"."""
    rx = HEAD_NUM.get(int(h.name[1]))
    first = h.contents[0] if h.contents else None
    m = rx.match(first) if rx is not None and isinstance(first, str) else None
    if not m:     # no number: still one box, or the words and an inline formula become separate flex items
        if h.name in ("h2", "h3", "h4") and h.contents:
            rest = soup.new_tag("span", attrs={"class": "h-text"})
            for c in list(h.contents):
                rest.append(c.extract())
            h.append(rest)
        return
    num = soup.new_tag("span", attrs={"class": "h-num"})
    num.string = m.group(1)
    rest = soup.new_tag("span", attrs={"class": "h-text"})
    first.replace_with(num)
    rest.append(first[m.end():])
    for sib in list(num.next_siblings):
        rest.append(sib.extract())
    num.insert_after(rest)
    num.insert_after(" ")


def wrap_tables(soup: BeautifulSoup) -> None:
    """Page tables get a scrolling card; tables that are part of an equation figure keep the figure's layout."""
    for table in soup.find_all("table"):
        if table.find_parent("figure", class_="eq-live") is None:
            table.wrap(soup.new_tag("div", attrs={"class": "table-wrap"}))


def prose_word_count(soup: BeautifulSoup) -> int:
    """Words a reader reads: not code (<pre>) and not the data behind interactive charts (<script>)."""
    return sum(len(re.findall(r"[A-Za-z0-9][\w'’-]*", PLACEHOLDER.sub(" x ", s)))
               for s in soup.find_all(string=True) if not s.find_parent(["pre", "script"]))


def slugify(text: str) -> str:
    text = re.sub(r"\\[a-zA-Z]+", " ", text)              # TeX commands
    s = re.sub(r"[^\w\s.-]", "", text.lower())
    s = re.sub(r"[\s_.]+", "-", s).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    if len(s) > 60:
        s = s[:60].rsplit("-", 1)[0]
    return s or "section"


def unique(slug: str, used: set[str]) -> str:
    base, k = slug, 2
    while slug in used or slug in RESERVED_IDS:
        slug, k = f"{base}-{k}", k + 1
    used.add(slug)
    return slug


def is_placeholder(value) -> bool:
    return any(h in str(value) for h in PLACEHOLDER_HINTS)


# ───────────────────────────── build ─────────────────────────────
def build(cfg: dict | None = None, quiet: bool = False, dev: bool = False) -> tuple[Path, Page]:
    t0 = time.time()
    cfg = cfg or load_config()
    out = ROOT / cfg["output_dir"]
    tmp = out.with_name(out.name + ".tmp")
    nb_path = ROOT / cfg["notebook"]
    try:
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise RuntimeError(f"{nb_path.name} is not valid JSON: {e}") from None

    # build into docs.tmp/ and swap at the end: the served folder is never half-built
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "assets" / "outputs").mkdir(parents=True)
    (tmp / "assets" / "figures").mkdir(parents=True)
    page = Page(cfg=cfg, out=tmp)

    # 1) cells → html (math as placeholders)
    # the plot of the code cell tagged hero-chart: the intro shows its PNG as an attachment; the site draws it live
    hero_chart = None
    for cell in nb["cells"]:
        if cell["cell_type"] == "code" and "hero-chart" in cell.get("metadata", {}).get("tags", []):
            for o in cell.get("outputs", []):
                data = o.get("data", {})
                if "image/png" in data and CHART_MIME in data:
                    hero_chart = (base64.b64decode(text_of(data["image/png"])), data[CHART_MIME])
    chunks = []
    for i, cell in enumerate(nb["cells"]):
        tags = set(cell.get("metadata", {}).get("tags", []))
        if "remove-cell" in tags:
            continue
        if cell["cell_type"] == "markdown" and "hero" in tags:
            # the hero block: the opening paragraph and the key picture, before the outline. Its equation figures are
            # drawn in step 3, unnumbered.
            body = page.markdown(text_of(cell["source"]), cell.get("attachments"), f"cell {i}")
            intro = " outline-intro" if "outline-intro" in tags else ""
            chunks.append(f'<section class="hero-intro cell md-cell{intro}">{body}</section>')
        elif cell["cell_type"] == "markdown":
            body = page.markdown(text_of(cell["source"]), cell.get("attachments"), f"cell {i}")
            extra = " no-outline" if "no-outline" in tags else ""     # e.g. Acknowledgements: on the page, not in the contents
            extra += " outline-intro" if "outline-intro" in tags else ""  # its ### headings: the "Introduction" group
            chunks.append(f'<div class="cell md-cell{extra}">{body}</div>')
        elif cell["cell_type"] == "code":
            chunks.append(page.code_cell(cell, i))
    soup = BeautifulSoup("".join(chunks), "html.parser")

    # 2) title block: the notebook's first H1 (+ a subtitle heading right after it) becomes the page header.
    #    site.yaml `title` / `subtitle`, if set, override it.
    title, subtitle = cfg.get("title"), cfg.get("subtitle")
    first_h1 = soup.find("h1")
    if first_h1 is not None:
        nb_title = page.math.tex_of(first_h1.get_text(" ", strip=True))
        nxt = first_h1.find_next_sibling()
        nb_sub = None
        if nxt is not None and nxt.name in ("h3", "h4") and not re.match(r"\s*(\d|part\b|appendix\b)",
                                                                       nxt.get_text(), flags=re.I):
            nb_sub = page.math.tex_of(nxt.get_text(" ", strip=True))
            nxt.decompose()
            nxt = first_h1.find_next_sibling()
        if nxt is not None and nxt.name == "hr":
            nxt.decompose()
        first_h1.decompose()
        title, subtitle = title or nb_title, subtitle or nb_sub
    title = title or nb_path.stem.replace("_", " ")

    # 3) equation figures, other images, headings, tables, links
    fig_url, plot_url = cfg.get("figure_url") or "\0", cfg.get("plot_url") or "\0"
    for img in soup.find_all("img"):
        src = img.get("src", "")
        stem = Path(src.removeprefix("attachment:")).stem
        hero = img.find_parent("section", class_="hero-intro") is not None
        holder = img.parent                    # the notebook centres its pictures: <div align="center"><img></div>
        if (src.startswith((fig_url, plot_url)) and holder is not None and holder.name == "div"
                and holder.get("align") == "center" and len(holder.find_all(True)) == 1):
            p = soup.new_tag("p")              # the site lays it out as markdown's ![alt](src) would: <p><img></p>
            holder.replace_with(p)
            p.append(img)
            del img["width"]
        if src.startswith(fig_url) and (FIG_DIR / "svg" / f"{stem}.svg").exists():
            page.figure(img, soup, hero=hero)
        elif re.match(r"(attachment:|(\./)?figures/(png|svg)/)", src) and (FIG_DIR / "svg" / f"{stem}.svg").exists():
            page.figure(img, soup, hero=hero)
        elif hero and hero_chart is not None and (src.startswith(plot_url) and stem == "impact_gap" or
                                                  img.get("data-attachment") and Path(img["data-attachment"]).stem == "impact_gap"):
            chart = BeautifulSoup(page.chart_tag(*hero_chart, img.get("alt", "")), "html.parser")
            (img.parent if img.parent.name == "p" and len(img.parent.contents) == 1 else img).replace_with(chart)
        elif src.startswith("figures/"):
            page.problems.append(f"missing figure: {src} (no figures/svg/{stem}.svg)")
        elif src and not re.match(r"(https?:|data:|assets/)", src):
            local = ROOT / src
            if local.is_file():
                (tmp / "assets" / "images").mkdir(exist_ok=True)
                shutil.copy(local, tmp / "assets" / "images" / local.name)
                img["src"] = f"assets/images/{local.name}"
            else:
                page.problems.append(f"image not found: {src}")
    for b in soup.select("details > summary > b"):    # the notebook bolds toggle labels for GitHub (it drops <summary>);
        if len(b.parent.find_all(True, recursive=False)) == 1 and not b.parent.get_text().replace(b.get_text(), "").strip():
            b.unwrap()                                 # the site's summary style already sets them in bold
    figures_replace_equations(soup, page)
    color_marks(soup)
    for p in soup.find_all("p"):                       # "Paper Link: …" under a method heading → a quiet meta line
        if p.get_text(strip=True).startswith("Paper Link:"):
            p["class"] = p.get("class", []) + ["paper-link"]
    # reading time: prose at 230 words a minute, visible code at 40 lines a minute. Outputs are not counted, and
    # neither is code that starts folded (hide-input, or longer than page.collapse_code_over lines).
    prose_words = prose_word_count(soup)
    fold = cfg["page"]["collapse_code_over"]
    code_lines = 0
    for c in nb["cells"]:
        tags = set(c.get("metadata", {}).get("tags", []))
        n = len(text_of(c.get("source")).strip().splitlines())
        if c["cell_type"] != "code" or {"remove-cell", "remove-input", "hide-input"} & tags:
            continue
        if fold and n > fold and "show-input" not in tags:
            continue
        code_lines += n
    reading_minutes = max(1, math.ceil(prose_words / 230 + code_lines / 40))
    for tag in soup.find_all(True):                    # math in attributes (alt, title, href): plain TeX
        for k, v in list(tag.attrs.items()):
            if isinstance(v, str) and "KXMATH" in v:
                tag[k] = page.math.tex_of(v)

    used: set[str] = set()
    toc, parent = [], ""
    for h in soup.find_all(["h1", "h2", "h3", "h4"]):
        level = int(h.name[1])
        text = page.math.tex_of(h.get_text(" ", strip=True))
        own = slugify(text)
        if level <= 2:
            parent = own
            slug = own
        else:   # sub-headings ("Code", "Algorithm Details", …) get their section's number: "8-code", "5-the-math-…"
            m = re.match(r"(part-[a-z0-9]+|\d+(?:-\d+)*|[a-z])-", parent)
            short = m.group(1) if m else "-".join(parent.split("-")[:2])
            slug = own if not short or re.match(r"\d+(?:-\d+)+-", own) else f"{short}-{own}"   # "2.2.1 …" has it already
        if slug[0].isdigit():
            slug = "sec-" + slug                       # ids that start with a letter are easier to use in CSS/JS
        h["id"] = unique(slug, used)
        if level >= 3 and text.strip().lower() == "code":
            h["class"] = h.get("class", []) + ["code-heading"]
        number_heading(h, soup)
        label = h.decode_contents()
        anchor = soup.new_tag("a", href=f"#{h['id']}", attrs={"class": "anchor", "aria-hidden": "true", "tabindex": "-1"})
        anchor.string = "#"
        h.append(anchor)
        if level in cfg["page"]["toc_levels"] and h.find_parent(class_="no-outline") is None:
            toc.append({"level": level, "id": h["id"], "html": label})
        elif level == 3 and h.find_parent(class_="outline-intro") is not None:
            # the introduction: one group, named "Introduction", that links to its first heading
            if not any(t.get("intro") for t in toc):
                toc.append({"level": min(cfg["page"]["toc_levels"]), "id": h["id"], "html": INTRO_LABEL, "intro": True})
            else:
                toc.append({"level": max(cfg["page"]["toc_levels"]), "id": h["id"], "html": label, "intro": True})
    for a in soup.find_all("a", id=True):    # the notebook's anchor above a heading (for Jupyter): the heading has it
        h = a.find_next(["h1", "h2", "h3", "h4"])
        if not a.get("href") and not a.get_text(strip=True) and h is not None and h.get("id") == a["id"]:
            p = a.parent
            a.decompose()
            if p is not None and p.name == "p" and not p.get_text(strip=True) and not p.find(True):
                p.decompose()                      # markdown wrapped the anchor line in a paragraph of its own
    from bs4 import Comment
    for c in soup.find_all(string=lambda s: isinstance(s, Comment) and s.strip() in ("outline:start", "outline:end")):
        if c.strip() == "outline:start":       # the linked outline (scripts/make_outline.py): a card on the page
            ul = c.find_next_sibling("ul")
            if ul is not None:
                ul["class"] = ul.get("class", []) + ["outline"]
                nav = soup.new_tag("nav", attrs={"class": "outline-card", "aria-label": "Outline"})
                ul.wrap(nav)
                heading = nav.find_previous_sibling(True)          # the "**Outline**" line goes inside the card
                if heading is not None and heading.name == "p" and heading.get_text(strip=True) == "Outline":
                    heading.extract()
                    heading.attrs = {"class": "outline-title"}
                    if heading.strong is not None:
                        heading.strong.unwrap()
                    nav.insert(0, heading)
                    # the sidebar already lists every section, so the page shows the roadmap and folds the full list
                    fold = soup.new_tag("details", attrs={"class": "outline-fold"})
                    heading.name, heading.string = "summary", "Full outline"
                    ul.wrap(fold)
                    fold.insert(0, heading.extract())
        c.extract()
    for code in soup.select(".md-cell pre > code[class]"):
        lang = next((c[9:] for c in code["class"] if c.startswith("language-")), "")
        if lang:
            code.parent["data-lang"] = LANG_NAMES.get(lang, lang.capitalize())
    wrap_tables(soup)
    ids = {el["id"] for el in soup.find_all(id=True)} | RESERVED_IDS
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("#") and len(href) > 1 and href[1:] not in ids:
            page.problems.append(f"broken link to {href} (no heading or element with that id)")

    # 4) math, one KaTeX call for the whole page
    body = page.math.substitute(str(soup))
    for t in toc:   # drop the MathML copy in the TOC so screen readers do not read it twice
        t["html"] = re.sub(r'<span class="katex-mathml">.*?</math></span>', "", page.math.substitute(t["html"]),
                           flags=re.S)
    top = min(cfg["page"]["toc_levels"])
    toc_tree = []
    for t in toc:
        if t["level"] == top or not toc_tree:
            toc_tree.append({**t, "children": []})
        else:
            toc_tree[-1]["children"].append(t)

    # 5) assets
    shutil.copytree(WEB / "static", tmp / "static")
    for stem in sorted(page.used_figures):
        shutil.copy(FIG_DIR / "svg" / f"{stem}.svg", tmp / "assets" / "figures" / f"{stem}.svg")
    links = {k: v for k, v in cfg["links"].items() if not (isinstance(v, str) and is_placeholder(v))}
    for k, v in cfg["links"].items():
        if isinstance(v, str) and is_placeholder(v):
            page.notices.append(f"site.yaml: links.{k} is still a placeholder; its button is hidden")
    authors = [a for a in cfg["authors"] if not is_placeholder(a)]
    if len(authors) != len(cfg["authors"]):
        page.notices.append("site.yaml: authors still contains a placeholder name; it is hidden")
    if links.get("notebook_download"):
        shutil.copy(nb_path, tmp / nb_path.name)
    light = HtmlFormatter(style="friendly").get_style_defs(".highlight")
    dark = HtmlFormatter(style="github-dark").get_style_defs(":root[data-theme=dark] .highlight")
    (tmp / "static" / "css" / "pygments.css").write_text(light + "\n" + dark, encoding="utf-8")
    (tmp / ".nojekyll").write_text("")
    (tmp / "build-id.txt").write_text(f"{time.time():.3f}")

    def version(rel: str) -> str:
        return hashlib.sha1((tmp / rel).read_bytes()).hexdigest()[:10]

    env = Environment(loader=FileSystemLoader(WEB / "templates"), autoescape=True)
    html_out = env.get_template("page.html.j2").render(
        brand_html=html.escape(title).replace("Sampler", '<span class="w-sampler">Sampler</span>')
                                     .replace("Trainer", '<span class="w-learner">Trainer</span>'),
        reading_minutes=reading_minutes,
        cfg=cfg, title=title, subtitle=subtitle, authors=authors, links=links, body=body, toc=toc_tree,
        notebook_name=nb_path.name, server_math=page.math.server_side, dev=dev,
        build_time=time.strftime("%Y-%m-%d"), has_charts=page.n_charts > 0, has_eq="eq-live" in body,
        v={p: version(p) for p in ["static/css/site.css", "static/css/pygments.css", "static/js/site.js",
                                   "static/js/charts.js", "static/js/equations.js"]},
    )
    (tmp / "index.html").write_text(html_out, encoding="utf-8")

    # 6) checks that need the whole page
    if not page.math.server_side:
        page.problems.append("Node.js not found: math is rendered in the browser instead of at build time")
    page.problems += [f"math: {e}" for e in page.math.errors]
    if page.n_outputs == 0 and any(c["cell_type"] == "code" for c in nb["cells"]):
        page.problems.append("the page has no plots at all: was the notebook saved with its outputs?")
    for u in sorted(set(page.captions) - page.used_figures):
        page.notices.append(f"figures/captions.yaml: '{u}' is not used in the notebook")

    # swap in the finished build
    old = out.with_name(out.name + ".old")
    if old.exists():
        shutil.rmtree(old)
    if out.exists():
        os.replace(out, old)
    os.replace(tmp, out)
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)

    if not quiet:
        print(f"site: {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}/index.html  ({len(nb['cells'])} cells, {sum(not tr for _, _, tr in page.math.items)} equations, "
              f"{page.n_figures} figures, {page.n_outputs} plots ({page.n_charts} interactive), "
              f"{'KaTeX at build time' if page.math.server_side else 'KaTeX in the browser'}) in {time.time() - t0:.1f}s")
    for p in page.problems:
        print("  problem:", p, file=sys.stderr)
    for n in page.notices:
        print("  note:", n, file=sys.stderr)
    return out, page


# ───────────────────────────── watch / serve ─────────────────────────────
def watched_files(cfg: dict) -> list[Path]:
    files = [ROOT / "site.yaml", ROOT / cfg["notebook"], FIG_DIR / "captions.yaml", FIG_DIR / "replaces.yaml",
             FIG_DIR / "preamble.tex"]
    for folder in [FIG_DIR / "src", FIG_DIR / "svg", WEB / "templates", WEB / "static"]:
        files += [p for p in folder.rglob("*") if p.is_file()]
    return files + [WEB / "katex_render.cjs"]


def snapshot(cfg: dict) -> dict:
    return {str(p): p.stat().st_mtime for p in watched_files(cfg) if p.exists()}


def rebuild_figures_if_needed(before: dict, after: dict) -> None:
    if not any(k.endswith(".tex") and before.get(k) != after[k] for k in after):
        return
    print("figure sources changed: rebuilding figures…")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_figures.py")])
    if r.returncode == 0:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "embed_figures.py")])


def watch(serve: bool, port: int) -> None:
    cfg = load_config()
    build(cfg, dev=serve)
    if serve:
        import functools
        import http.server

        class Handler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def end_headers(self):
                self.send_header("Cache-Control", "no-store")
                super().end_headers()

        handler = functools.partial(Handler, directory=str(ROOT / cfg["output_dir"]))
        try:
            httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        except OSError as e:
            print(f"cannot serve on port {port} ({e.strerror}). Try: python website/build.py --serve --port {port + 1}",
                  file=sys.stderr)
            sys.exit(1)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        print(f"serving on http://localhost:{port}  (the page reloads after each rebuild; Ctrl+C to stop)")
    print("watching the notebook, figures (LaTeX too), captions, site.yaml and website/ …")
    last = snapshot(cfg)
    try:
        while True:
            time.sleep(1)
            now = snapshot(cfg)
            if now == last:
                continue
            rebuild_figures_if_needed(last, now)
            last = snapshot(cfg)
            try:
                cfg = load_config()
                build(cfg, dev=serve)
            except Exception as e:   # keep watching after a broken edit; docs/ keeps the last good build
                print(f"build failed: {type(e).__name__}: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--watch", action="store_true", help="rebuild whenever an input changes")
    ap.add_argument("--serve", action="store_true", help="watch and serve the site locally, with live reload")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--strict", action="store_true", help="fail on problems (missing outputs/figures, math, links)")
    args = ap.parse_args()
    if args.watch or args.serve:
        watch(args.serve, args.port)
        return 0
    try:
        _, page = build()
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.strict and page.problems:
        print(f"strict: {len(page.problems)} problem(s)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
