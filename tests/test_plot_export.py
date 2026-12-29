"""Tests for website/plot_export.py: matplotlib figure -> plain JSON spec the website draws with Plotly."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "website"))
import plot_export  # noqa: E402


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def test_line_and_fill():
    fig, ax = plt.subplots()
    x = np.arange(5.0)
    ax.plot(x, x ** 2, color="tab:blue", lw=2.2, ls="--", label="REINFORCE")
    ax.fill_between(x, x, x + 1, color="tab:blue", alpha=0.12)
    ax.set(title="Training", xlabel="training step", ylabel="success rate", ylim=(0, 1))
    ax.legend()
    a = plot_export.figure_spec(fig)["axes"][0]
    assert a["title"] == "Training" and a["xlabel"] == "training step" and a["ylabel"] == "success rate"
    assert a["ylim"] == [0, 1] and a["legend"] is True
    (line,) = a["lines"]
    assert line["x"] == [0, 1, 2, 3, 4] and line["y"] == [0, 1, 4, 9, 16]
    assert line["color"] == "#1f77b4" and line["width"] == 2.2 and line["dash"] == "dash"
    assert line["label"] == "REINFORCE" and line["ref"] == "data"
    (fill,) = a["fills"]
    assert fill["color"] == "#1f77b4" and abs(fill["alpha"] - 0.12) < 1e-9
    assert min(fill["y"]) == 0 and max(fill["y"]) == 5           # polygon covers the band from y=x to y=x+1


def test_bars_and_hbars():
    fig, (a1, a2) = plt.subplots(1, 2)
    a1.bar([0, 1], [0.5, -0.2], 0.4, color="teal", label="true update")
    a2.barh(0, 0.7, height=0.6, color="tab:green")
    s = plot_export.figure_spec(fig)["axes"]
    assert len(s) == 2 and s[0]["domain"][1] <= s[1]["domain"][0]   # left axes before right axes
    b = s[0]["bars"]
    assert [round(v["x"], 6) for v in b] == [0, 1] and [round(v["h"], 6) for v in b] == [0.5, -0.2]
    assert b[0]["orient"] == "v" and b[0]["label"] == "true update" and b[0]["color"] == "#008080"
    h = s[1]["bars"][0]
    assert h["orient"] == "h" and round(h["w"], 6) == 0.7 and round(h["y"], 6) == 0


def test_axvline_is_axes_ref():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    ax.axvline(0.4, color="black", ls="--")
    ax.axhline(0, color="dimgray")
    refs = sorted(line["ref"] for line in plot_export.figure_spec(fig)["axes"][0]["lines"])
    assert refs == ["data", "xaxes", "yaxes"]          # vline: x in data, y in axes; hline: the opposite


def test_spans_and_texts():
    fig, ax = plt.subplots()
    ax.plot([0, 2], [0, 2])
    ax.axvspan(0, 1, color="tab:orange", alpha=0.06)
    ax.text(0.5, 1.5, "q likes it more", color="tab:orange", fontsize=8, ha="center")
    ax.text(0.99, 0.97, "note", transform=ax.transAxes, ha="right", va="top")
    a = plot_export.figure_spec(fig)["axes"][0]
    (span,) = a["spans"]
    assert span["axis"] == "x" and span["lo"] == 0 and span["hi"] == 1 and span["color"] == "#ff7f0e"
    t = {x["text"]: x for x in a["texts"]}
    assert t["q likes it more"]["ref"] == "data" and t["q likes it more"]["ha"] == "center"
    assert t["note"]["ref"] == "axes" and t["note"]["va"] == "top"


def test_log_scale_and_categorical_ticks():
    fig, ax = plt.subplots()
    ax.bar([0, 1, 2], [1, 10, 100])
    ax.set_yscale("log")
    ax.set_xticks([0, 1, 2]); ax.set_xticklabels(["token 0", "token 1", "token 2"])
    a = plot_export.figure_spec(fig)["axes"][0]
    assert a["yscale"] == "log" and a["xscale"] == "linear"
    assert a["xticks"] == [[0, "token 0"], [1, "token 1"], [2, "token 2"]]


def test_spec_is_json_serialisable():
    fig, ax = plt.subplots()
    ax.plot(np.float32([0, 1]), np.int64([1, 2]))
    json.dumps(plot_export.figure_spec(fig))


def test_install_shows_bundle(monkeypatch):
    shown = []
    monkeypatch.setattr(plot_export, "_display", lambda bundle: shown.append(bundle))
    plot_export.install()
    try:
        plt.plot([0, 1], [1, 0]); plt.show()
    finally:
        plot_export.uninstall()
    (bundle,) = shown
    assert bundle["image/png"] and plot_export.MIME in bundle
    assert plt.get_fignums() == []                      # the figure was closed, as the inline backend does


def test_install_falls_back_to_png(monkeypatch):
    shown = []
    monkeypatch.setattr(plot_export, "_display", lambda bundle: shown.append(bundle))
    monkeypatch.setattr(plot_export, "figure_spec", lambda fig: 1 / 0)
    plot_export.install()
    try:
        plt.plot([0, 1]); plt.show()
    finally:
        plot_export.uninstall()
    (bundle,) = shown
    assert sorted(bundle) == ["image/png", "text/html"]      # the picture and its centred copy, no chart data


def test_math_labels_become_plotly_html():
    # matplotlib math in titles, axis labels, legend names, tick labels and texts: Plotly gets pi with an HTML subscript
    fig, ax = plt.subplots()
    ax.bar([0, 1], [0.3, 0.7], label=r"$\pi_{\mathrm{trainer}}$")
    ax.set_xticks([0, 1]); ax.set_xticklabels(["a", r"PPO-Simplified on $\pi_{\mathrm{sampler}}$"])
    ax.set(title=r"Toy: $\pi_{\mathrm{trainer}}$ vs $\pi_{\mathrm{sampler}}$",
           xlabel=r"ratio $\rho = \pi_{\mathrm{trainer}}/\pi_{\mathrm{old}}$", ylabel=r"adjusted ratio $\tilde{r}_t$, $\log \pi$")
    ax.text(0, 0.5, r"$\pi_{\mathrm{sampler}} \neq \pi_{\mathrm{trainer}}$")
    a = plot_export.figure_spec(fig)["axes"][0]
    assert a["title"] == "Toy: π<sub>trainer</sub> vs π<sub>sampler</sub>"
    assert a["xlabel"] == "ratio ρ = π<sub>trainer</sub>/π<sub>old</sub>" and a["ylabel"] == "adjusted ratio r\u0303<sub>t</sub>, log π"
    assert a["bars"][0]["label"] == "π<sub>trainer</sub>"
    assert a["xticks"][1][1] == "PPO-Simplified on π<sub>sampler</sub>"
    assert a["texts"][0]["text"] == "π<sub>sampler</sub> ≠ π<sub>trainer</sub>"
    assert plot_export.math_html(r"$x_{t}$, plain text") == "x<sub>t</sub>, plain text"
    assert plot_export.math_html("no math here") == "no math here"
