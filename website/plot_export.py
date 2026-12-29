"""Save the data behind every matplotlib plot, so the website can redraw it with Plotly (animated, hoverable).

A hidden cell in the notebook calls `install()`. From then on `plt.show()` displays ONE output per figure that carries
both the usual PNG and a small JSON description of what was drawn:

    {"image/png": <the same PNG the inline backend makes>, "application/vnd.tim.plot+json": figure_spec(fig)}

Jupyter, Colab and GitHub do not know the JSON type, so they show the PNG exactly as before. website/build.py turns
the JSON into an interactive chart and keeps the PNG as its fallback. If describing a figure fails for any reason,
the PNG alone is shown: plotting never breaks because of this module.
"""
from __future__ import annotations

import base64
import math
import re

import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import to_hex, to_rgba
from matplotlib.container import BarContainer
from matplotlib.ticker import FixedFormatter, FixedLocator

MIME = "application/vnd.tim.plot+json"
DASHES = {"-": "solid", "solid": "solid", "--": "dash", "dashed": "dash", ":": "dot", "dotted": "dot",
          "-.": "dashdot", "dashdot": "dashdot"}
MARKERS = {"o": "circle", "D": "diamond", "d": "diamond", "s": "square", "^": "triangle-up", "v": "triangle-down",
           "x": "x", "+": "cross", "*": "star", ".": "circle"}


def _num(v):
    v = float(v)
    return None if math.isnan(v) or math.isinf(v) else round(v, 6)


def _nums(values) -> list:
    return [_num(v) for v in values]


def _color(c) -> tuple[str, float]:
    rgba = to_rgba(c)
    return to_hex(rgba[:3]), round(rgba[3], 4)


_TEX = {r"\pi": "π", r"\rho": "ρ", r"\neq": "≠", r"\ne": "≠", r"\sim": "~", r"\|": "‖", r"\,": "\u2009", r"\;": " "}


def _math(m: str) -> str:
    """The small part of matplotlib math the notebook uses, as Plotly HTML: \\pi_{\\mathrm{trainer}} -> π<sub>trainer</sub>."""
    m = re.sub(r"\\(?:mathrm|rm|text)\s*\{([^{}]*)\}", r"\1", m)
    m = re.sub(r"\\tilde\s*(?:\{(\w)\}|(\w))", lambda g: (g[1] or g[2]) + "\u0303", m)     # \tilde{r} -> r with a combining tilde
    m = re.sub(r"\\(log|min|max)\s*", r"\1 ", m)
    for tex, ch in sorted(_TEX.items(), key=lambda kv: -len(kv[0])):
        m = m.replace(tex, ch)
    m = re.sub(r"_\{([^{}]*)\}", r"<sub>\1</sub>", m)
    m = re.sub(r"_(\w)", r"<sub>\1</sub>", m)
    return m.replace("{", "").replace("}", "").strip()


def math_html(s: str) -> str:
    """Text with $...$ math (matplotlib mathtext) -> the same text with that math written as Plotly HTML."""
    return re.sub(r"\$([^$]+)\$", lambda g: _math(g[1]), s) if isinstance(s, str) and "$" in s else s


def _label(artist_label) -> str | None:
    s = artist_label if isinstance(artist_label, str) else None
    return None if not s or s.startswith("_") else math_html(s)


def _ticks(axis) -> list | None:
    """Only fixed (categorical) tick labels are kept; numeric ticks are left to Plotly."""
    fmt = axis.get_major_formatter()
    if isinstance(fmt, FixedFormatter):
        labels = list(fmt.seq)
    elif isinstance(axis.get_major_locator(), FixedLocator):      # set_xticks + set_xticklabels (matplotlib >= 3.5)
        labels = [t.get_text() for t in axis.get_ticklabels()]
    else:
        return None
    if not any(str(lab).strip() for lab in labels):
        return None
    return [[_num(pos), math_html(str(lab))] for pos, lab in zip(axis.get_majorticklocs(), labels)]


def _axes_spec(ax) -> dict:
    pos = ax.get_position()
    xa, ya = ax.get_xaxis_transform(), ax.get_yaxis_transform()
    spec = {"domain": _nums([pos.x0, pos.x1, pos.y0, pos.y1]), "title": math_html(ax.get_title()),
            "xlabel": math_html(ax.get_xlabel()), "ylabel": math_html(ax.get_ylabel()), "xlim": _nums(ax.get_xlim()), "ylim": _nums(ax.get_ylim()),
            "xscale": ax.get_xscale(), "yscale": ax.get_yscale(), "xticks": _ticks(ax.xaxis),
            "yticks": _ticks(ax.yaxis), "legend": ax.get_legend() is not None,
            "lines": [], "fills": [], "bars": [], "spans": [], "texts": []}

    for line in ax.get_lines():
        tr = line.get_transform()
        ref = "data" if tr == ax.transData else "xaxes" if tr == xa else "yaxes" if tr == ya else None
        if ref is None:
            continue
        color, alpha = _color(line.get_color())
        a = line.get_alpha()
        marker = MARKERS.get(str(line.get_marker()))
        spec["lines"].append({"x": _nums(line.get_xdata()), "y": _nums(line.get_ydata()), "color": color,
                              "alpha": round(a if a is not None else alpha, 4), "width": round(line.get_linewidth(), 3),
                              "dash": DASHES.get(str(line.get_linestyle()), "dash"), "label": _label(line.get_label()),
                              "marker": marker, "ref": ref,
                              "visible_line": str(line.get_linestyle()) not in ("None", "none", "", " ")})

    for coll in ax.collections:
        if not isinstance(coll, PolyCollection) or not coll.get_paths():
            continue
        fc = coll.get_facecolor()
        if not len(fc):
            continue
        color, alpha = _color(fc[0])
        for path in coll.get_paths():
            v = path.vertices
            spec["fills"].append({"x": _nums(v[:, 0]), "y": _nums(v[:, 1]), "color": color, "alpha": alpha})

    in_bars = set()
    for cont in ax.containers:
        if not isinstance(cont, BarContainer):
            continue
        label = _label(cont.get_label())
        orient = "h" if getattr(cont, "orientation", "vertical") == "horizontal" else "v"
        for r in cont.patches:
            in_bars.add(id(r))
            color, alpha = _color(r.get_facecolor())
            bar = {"orient": orient, "color": color, "alpha": alpha, "label": label,
                   "w": _num(r.get_width()), "h": _num(r.get_height())}
            if orient == "v":
                bar.update(x=_num(r.get_x() + r.get_width() / 2), y=_num(r.get_y()))
            else:
                bar.update(x=_num(r.get_x()), y=_num(r.get_y() + r.get_height() / 2))
            spec["bars"].append(bar)

    for patch in ax.patches:
        if id(patch) in in_bars:
            continue
        tr = patch.get_transform()
        verts = patch.get_patch_transform().transform(patch.get_path().vertices)
        color, alpha = _color(patch.get_facecolor())
        if patch.get_alpha() is not None:
            alpha = round(patch.get_alpha(), 4)
        if ax.get_xaxis_transform() in _parts(tr):
            spec["spans"].append({"axis": "x", "lo": _num(verts[:, 0].min()), "hi": _num(verts[:, 0].max()),
                                  "color": color, "alpha": alpha})
        elif ax.get_yaxis_transform() in _parts(tr):
            spec["spans"].append({"axis": "y", "lo": _num(verts[:, 1].min()), "hi": _num(verts[:, 1].max()),
                                  "color": color, "alpha": alpha})

    for t in ax.texts:
        tr = t.get_transform()
        ref = "data" if tr == ax.transData else "axes" if tr == ax.transAxes else None
        if ref is None or not t.get_text().strip():
            continue
        x, y = t.get_position()
        spec["texts"].append({"x": _num(x), "y": _num(y), "ref": ref, "text": math_html(t.get_text()),
                              "color": _color(t.get_color())[0], "size": round(t.get_fontsize(), 2),
                              "ha": t.get_ha(), "va": t.get_va(), "rotation": _num(t.get_rotation()),
                              "bold": t.get_fontweight() in ("bold", 700, "heavy")})
    return spec


def _parts(tr):
    """A patch's transform is (patch transform) + (axes transform); list the pieces so spans can be recognised."""
    out, stack = [], [tr]
    while stack:
        t = stack.pop()
        out.append(t)
        for name in ("_a", "_b"):
            if hasattr(t, name):
                stack.append(getattr(t, name))
    return out


def figure_spec(fig) -> dict:
    """A JSON-ready description of every axes in `fig` (lines, bands, bars, shaded spans, labels)."""
    axes = [ax for ax in fig.get_axes() if ax.get_visible()]
    return {"size": _nums(fig.get_size_inches()), "axes": [_axes_spec(ax) for ax in axes]}


# ── plt.show() hook ───────────────────────────────────────────────────────────────────────────────────────────────
_original_show = None


def centred(png_b64: str) -> str:
    """The plot as HTML, centred: GitHub and Colab put a plain image output on the left (scripts/embed_figures.py
    adds the same copy to saved outputs)."""
    return f'<div align="center"><img src="data:image/png;base64,{png_b64}" alt="plot"></div>'


def _display(bundle: dict) -> None:
    from IPython.display import display
    display(bundle, raw=True)


def _png(fig) -> bytes:
    from IPython.core.pylabtools import print_figure
    try:
        from matplotlib_inline.backend_inline import InlineBackend
        kwargs = dict(InlineBackend.instance().print_figure_kwargs)
    except Exception:
        kwargs = {"bbox_inches": "tight"}
    return print_figure(fig, "png", **kwargs)


def _show(*args, **kwargs) -> None:
    for num in plt.get_fignums():
        fig = plt.figure(num)
        png = base64.b64encode(_png(fig)).decode("ascii")
        bundle = {"image/png": png, "text/html": centred(png)}   # GitHub and Colab show the HTML copy, centred
        try:
            bundle[MIME] = figure_spec(fig)
        except Exception:
            pass                               # the PNG alone: the page still shows the plot
        _display(bundle)
        plt.close(fig)


def install() -> None:
    """Make plt.show() also save each figure's data (see the module docstring). Safe to call twice."""
    global _original_show
    if _original_show is None:
        _original_show = plt.show
        plt.show = _show


def uninstall() -> None:
    global _original_show
    if _original_show is not None:
        plt.show = _original_show
        _original_show = None
