// Tests for website/static/js/charts.js: the plot spec (from website/plot_export.py) -> Plotly data + layout.
// Run: node tests/test_charts.cjs
"use strict";
const assert = require("assert");
const path = require("path");
const { toPlotly, startState, revealFrame, paletteFor, endLabels, CONFIG } = require(path.join(__dirname, "..", "website", "static", "js", "charts.js"));

const axes = (over) => Object.assign({
  domain: [0.1, 0.9, 0.1, 0.9], title: "", xlabel: "", ylabel: "", xlim: [0, 10], ylim: [0, 1],
  xscale: "linear", yscale: "linear", xticks: null, yticks: null, legend: true,
  lines: [], fills: [], bars: [], spans: [], texts: [],
}, over);
const line = (over) => Object.assign({ x: [0, 1], y: [0, 1], color: "#1f77b4", alpha: 1, width: 2, dash: "solid",
  label: "TIS", marker: null, ref: "data", visible_line: true }, over);

const tests = {
  "one trace per line and per bar label"() {
    const spec = { size: [8, 4], axes: [axes({
      lines: [line({ label: "TIS" }), line({ label: "IS", color: "#cf9400" })],
      bars: [{ orient: "v", x: 0, y: 0, w: 0.4, h: 0.5, color: "#526174", alpha: 1, label: "true update" },
             { orient: "v", x: 1, y: 0, w: 0.4, h: -0.2, color: "#526174", alpha: 1, label: "true update" }],
    })] };
    const { data } = toPlotly(spec, { dark: false });
    const names = data.filter((t) => t.showlegend !== false).map((t) => t.name);
    assert.deepStrictEqual(names.sort(), ["IS", "TIS", "true update"]);
    const bar = data.find((t) => t.type === "bar");
    assert.deepStrictEqual(bar.y, [0.5, -0.2]);
    assert.deepStrictEqual(bar.base, [0, 0]);
  },

  "subplot domains follow the matplotlib layout"() {
    const spec = { size: [13, 4], axes: [axes({ domain: [0.05, 0.55, 0.1, 0.9] }), axes({ domain: [0.65, 0.95, 0.1, 0.9] })] };
    const { layout } = toPlotly(spec, { dark: false });
    assert.ok(layout.xaxis.domain[1] <= layout.xaxis2.domain[0], "left axes ends before right axes starts");
    assert.strictEqual(layout.xaxis2.anchor, "y2");
    assert.strictEqual(layout.yaxis2.anchor, "x2");
  },

  "reference lines become shapes"() {
    const spec = { size: [8, 4], axes: [axes({ lines: [line({ ref: "xaxes", x: [0.4, 0.4], y: [0, 1], label: null })] })] };
    const { data, layout } = toPlotly(spec, { dark: false });
    assert.strictEqual(data.length, 0);
    const s = layout.shapes[0];
    assert.strictEqual(s.type, "line");
    assert.strictEqual(s.xref, "x");
    assert.strictEqual(s.yref, "y domain");
    assert.strictEqual(s.x0, 0.4);
  },

  "log axes use log10 ranges"() {
    const spec = { size: [8, 4], axes: [axes({ yscale: "log", ylim: [1, 1000] })] };
    const { layout } = toPlotly(spec, { dark: false });
    assert.strictEqual(layout.yaxis.type, "log");
    assert.deepStrictEqual(layout.yaxis.range.map((v) => Math.round(v * 1e6) / 1e6), [0, 3]);
  },

  "categorical ticks are kept"() {
    const spec = { size: [8, 4], axes: [axes({ xticks: [[0, "token 0"], [1, "token 1"]] })] };
    const { layout } = toPlotly(spec, { dark: false });
    assert.deepStrictEqual(layout.xaxis.tickvals, [0, 1]);
    assert.deepStrictEqual(layout.xaxis.ticktext, ["token 0", "token 1"]);
  },

  "side-by-side titles wrap and stay over their own subplot"() {
    const long = "How hard is each prompt? Share of all answers that are correct";
    const spec = { size: [13, 4], axes: [axes({ domain: [0.05, 0.5, 0.1, 0.9], title: long }),
                                         axes({ domain: [0.55, 0.95, 0.1, 0.9], title: "This batch: how often each target was drawn" })] };
    const { layout } = toPlotly(spec, { dark: false });
    const [t1, t2] = layout.annotations;
    assert.ok(t1.text.includes("<br>"), "a long title is wrapped");
    assert.ok(t1.x <= layout.xaxis.domain[1] && t2.x >= layout.xaxis2.domain[0], "each title sits over its own axes");
    assert.strictEqual(t1.xanchor, "center", "centred on its axes (Plotly auto-anchors left near the edge)");
  },

  "no trace carries a key set to undefined (Plotly's cleanData looks inside any key that exists)"() {
    const spec = { size: [8, 4], axes: [axes({ lines: [line({ label: null }), line({ marker: null })] })] };
    const { data } = toPlotly(spec, { dark: false });
    data.forEach((t) => Object.keys(t).forEach((k) => assert.notStrictEqual(t[k], undefined, "trace key '" + k + "' is undefined")));
  },

  "draw-in: lines start with 2 points and grow to all of them"() {
    const spec = { size: [8, 4], axes: [axes({ lines: [line({ x: [0, 1, 2, 3, 4, 5], y: [0, 1, 2, 3, 4, 5] })],
      bars: [{ orient: "h", x: 0, y: 0, w: 0.8, h: 0.6, color: "#0b7a24", alpha: 1, label: null }] })] };
    const start = startState(toPlotly(spec, { dark: false }).data);
    const ln = start.find((t) => t._role === "line"), bar = start.find((t) => t._role === "bar");
    assert.deepStrictEqual(ln.x, [0, 1]);
    assert.deepStrictEqual(bar.x, [0]);                       // horizontal bars grow along x
    const half = revealFrame(start, 0.5), end = revealFrame(start, 1);
    assert.strictEqual(half.lines.x[0].length, 3);
    assert.deepStrictEqual(end.lines.x[0], [0, 1, 2, 3, 4, 5]);
    assert.deepStrictEqual(end.bars[0].values, [0.8]);
  },

  "narrow screens stack side-by-side subplots"() {
    const spec = { size: [13, 4], axes: [axes({ domain: [0.05, 0.55, 0.1, 0.9], title: "Training" }),
                                         axes({ domain: [0.65, 0.95, 0.1, 0.9], title: "Final" })] };
    const { layout } = toPlotly(spec, { dark: false, narrow: true });
    assert.deepStrictEqual(layout.xaxis.domain, [0, 1]);
    assert.deepStrictEqual(layout.xaxis2.domain, [0, 1]);
    assert.ok(layout.yaxis.domain[0] > layout.yaxis2.domain[1], "first subplot above the second");
    assert.strictEqual(layout.meta.stacked, 2);
    const plotPx = layout.height - layout.margin.t - layout.margin.b;
    const gapPx = (layout.yaxis.domain[0] - layout.yaxis2.domain[1]) * plotPx;
    assert.ok(gapPx >= 80 && gapPx <= 130, `gap ${gapPx}px: room for an axis title and the next title, no dead space`);
  },

  "narrow screens: a bars-only panel is shorter than a curve panel"() {
    const spec = { size: [13, 4], axes: [
      axes({ domain: [0.05, 0.55, 0.1, 0.9], title: "Training", lines: [line()] }),
      axes({ domain: [0.65, 0.95, 0.1, 0.9], title: "Final", bars: [{ orient: "h", x: 0, y: 0, w: 0.5, h: 0.4, color: "#cf9400", alpha: 1, label: null }] })] };
    const { layout } = toPlotly(spec, { dark: false, narrow: true });
    const h1 = layout.yaxis.domain[1] - layout.yaxis.domain[0], h2 = layout.yaxis2.domain[1] - layout.yaxis2.domain[0];
    assert.ok(h2 < h1 * 0.75, `bar panel ${h2} vs curve panel ${h1}`);
    assert.ok(layout.height > 0 && layout.height < 760, `total height ${layout.height}`);
  },

  "narrow screens: legend below everything, no tiny value labels, flat category labels"() {
    const spec = { size: [8, 4], axes: [axes({ xticks: [[0, "token 0\nR=1.0"]],
      texts: [{ x: 0, y: 0.1, ref: "data", text: "+0.12", color: "#696969", size: 7, ha: "center", va: "bottom", rotation: 0, bold: false },
              { x: 0, y: 0.9, ref: "data", text: "pushed up", color: "#0b7a24", size: 8, ha: "left", va: "bottom", rotation: 0, bold: false }] })] };
    const { layout } = toPlotly(spec, { dark: false, narrow: true });
    assert.strictEqual(layout.legend.yref, "container");
    assert.deepStrictEqual(layout.annotations.map((a) => a.text), ["pushed up"]);
    assert.strictEqual(layout.xaxis.tickangle, 0);
  },

  "titles wrap on visible text, not markup, and never leave an operator alone on a line"() {
    const title = "GRPO: largest gap |π<sub>sampler</sub>(y<sub>t</sub>) - π<sub>trainer</sub>(y<sub>t</sub>)| over the sampled tokens";
    const spec = { size: [6.4, 3.2], axes: [axes({ title, lines: [line()] })] };
    const phone = toPlotly(spec, { dark: false, narrow: true }).layout;
    const lines = phone.title.text.replace(/^<b>|<\/b>$/g, "").split("<br>");
    const visible = (t) => t.replace(/<[^>]+>/g, "");
    assert.ok(lines.length <= 4, "title in at most 4 lines on a phone (markup takes no room), got " + JSON.stringify(lines));
    lines.forEach((l) => assert.ok(!/^[-−=+\/]$/.test(visible(l).trim()), "operator alone on a line: " + JSON.stringify(lines)));
    lines.forEach((l) => assert.ok(!/[-−=+]$/.test(visible(l).trim()), "line ends with an operator: " + JSON.stringify(lines)));
  },
  "narrow screens wrap a long single title"() {
    const spec = { size: [8, 4], axes: [axes({ title: "IS recovers the true update exactly (on average)" })] };
    assert.ok(!toPlotly(spec, { dark: false }).layout.annotations[0].text.includes("<br>"), "fits on a desktop");
    const phone = toPlotly(spec, { dark: false, narrow: true }).layout;
    assert.ok(phone.title && phone.title.text.includes("<br>"), "wraps on a phone");
    // centred on the whole chart, not on a plot that long category names push sideways
    assert.strictEqual(phone.title.xref, "container"); assert.strictEqual(phone.title.x, 0.5);
    assert.ok(phone.title.text.replace(/<\/?b>/g, "").split("<br>").every((l) => l.length <= 28));
    assert.ok(!(phone.annotations || []).some((a) => a.text.includes("IS recovers")), "no second copy");
    const withLine = { size: [8, 4], axes: [axes({ title: "IS recovers the true update exactly (on average)", lines: [line({ label: "IS" })] })] };
    assert.strictEqual(toPlotly(withLine, { dark: false, narrow: true }).data.length, 1, "the panel still draws its traces");
  },

  "dark theme uses light text"() {
    const spec = { size: [8, 4], axes: [axes({})] };
    const light = toPlotly(spec, { dark: false }).layout.font.color;
    const dark = toPlotly(spec, { dark: true }).layout.font.color;
    assert.notStrictEqual(light, dark);
    assert.ok(parseInt(dark.slice(1, 3), 16) > 0x99, "dark-mode text is light");
  },

  // ── v2 design layer ──────────────────────────────────────────────────────────────────────────
  "paletteFor: the notebook's colours are the light theme, each with a dark step"() {
    assert.strictEqual(paletteFor("#dc3b3b", false), "#dc3b3b");     // the mismatch, not fixed
    assert.strictEqual(paletteFor("#dc3b3b", true), "#ef5f5f");
    assert.strictEqual(paletteFor("#1f5faa", true), "#82b4ff");      // the trainer, as in the equations
    assert.strictEqual(paletteFor("#123456", true), "#123456");      // unknown colours pass through
  },
  "lines use the palette colour of the theme"() {
    const spec = { size: [8, 4], axes: [axes({ lines: [line({ color: "#dc3b3b", label: "REINFORCE" })] })] };
    assert.strictEqual(toPlotly(spec, { dark: false }).data[0].line.color, "#dc3b3b");
    assert.strictEqual(toPlotly(spec, { dark: true }).data[0].line.color, "#ef5f5f");
    assert.strictEqual(toPlotly(spec, { dark: false }).data[0].line.width, 2);
  },
  "seed bands are light and the hover card shows mean ± std"() {
    const xs = [0, 1, 2];
    const spec = { size: [8, 4], axes: [axes({
      lines: [line({ x: xs, y: [0.2, 0.5, 0.7], color: "#cf9400", label: "IS" })],
      fills: [{ x: [0, 1, 2, 2, 1, 0], y: [0.1, 0.4, 0.6, 0.8, 0.6, 0.3], color: "#cf9400", alpha: 0.3 }],
    })] };
    const { data } = toPlotly(spec, { dark: false });
    const fill = data.find((t) => t._role === "fill"), ln = data.find((t) => t._role === "line");
    const alpha = Number(fill.fillcolor.match(/,([\d.]+)\)$/)[1]);
    assert.ok(alpha <= 0.16, `band alpha ${alpha}`);
    assert.deepStrictEqual(ln.customdata.map((v) => Math.round(v * 100) / 100), [0.1, 0.1, 0.1]);
    assert.ok(ln.hovertemplate.includes("±"));
  },
  "axes are quiet: no y-axis line, no box, soft grid"() {
    const { layout } = toPlotly({ size: [8, 4], axes: [axes({ lines: [line()] })] }, { dark: false });
    assert.strictEqual(layout.yaxis.showline, false);
    assert.ok(!layout.xaxis.mirror && !layout.yaxis.mirror);
    assert.ok(/0\.0[0-9]\)$/.test(layout.yaxis.gridcolor) || layout.yaxis.gridcolor.startsWith("rgba"));
  },
  "endLabels: one per named line at its last point, nudged apart"() {
    const traces = [
      { _role: "line", name: "IS", x: [0, 1, 2], y: [0, 0.5, 0.50], line: { color: "#f00" }, xaxis: "x", yaxis: "y" },
      { _role: "line", name: "TIS", x: [0, 1, 2], y: [0, 0.4, 0.51], line: { color: "#0f0" }, xaxis: "x", yaxis: "y" },
      { _role: "line", name: "", x: [0, 2], y: [1, 1], line: { color: "#999" }, xaxis: "x", yaxis: "y" },
    ];
    const ann = endLabels(traces, [0, 1], 200);                       // 200 px of plot for a y range of 1
    assert.strictEqual(ann.length, 2);
    assert.ok(ann.every((a) => a.x === 2));
    const ys = ann.map((a) => a.y).sort();
    assert.ok((ys[1] - ys[0]) * 200 >= 14 - 1e-9, `gap ${(ys[1] - ys[0]) * 200}px`);
    assert.ok(ann[0].text.includes("IS") || ann[1].text.includes("IS"));
  },
  "single-panel line charts get end labels instead of a legend"() {
    const spec = { size: [8, 3.4], axes: [axes({ lines: [line({ label: "IS", y: [0, 0.2] }), line({ label: "TIS", color: "#0b7a24", y: [0, 0.8] })] })] };
    const { layout } = toPlotly(spec, { dark: false });
    const ends = layout.annotations.filter((a) => a._end);
    assert.strictEqual(ends.length, 2);
    assert.strictEqual(layout.showlegend, false);
    assert.ok(layout.margin.r > 40);
    const phone = toPlotly(spec, { dark: false, narrow: true }).layout;   // phones keep the legend
    assert.strictEqual(phone.annotations.filter((a) => a._end).length, 0);
    assert.strictEqual(phone.showlegend, true);
  },
  "training curves can be replayed; other charts not"() {
    const steps = Array.from({ length: 30 }, (_, i) => i * 20);
    const curve = { size: [13, 3.8], axes: [axes({ domain: [0.05, 0.6, 0.1, 0.9], xlabel: "training step",
      lines: [line({ x: steps, y: steps.map((s) => s / 600), label: "IS" })],
      fills: [{ x: steps.concat(steps.slice().reverse()), y: steps.map(() => 0).concat(steps.map(() => 1)), color: "#1f77b4", alpha: 0.12 }] }),
      axes({ domain: [0.7, 0.95, 0.1, 0.9], bars: [{ orient: "h", x: 0, y: 0, w: 0.5, h: 0.4, color: "#cf9400", alpha: 1, label: null }] })] };
    assert.strictEqual(toPlotly(curve, { dark: false }).layout.meta.replay, true);
    const weights = { size: [8, 3.4], axes: [axes({ lines: [line({ label: "IS" })] })] };
    assert.ok(!(toPlotly(weights, { dark: false }).layout.meta || {}).replay);
  },
  "bars have rounded data ends"() {
    const spec = { size: [8, 4], axes: [axes({ bars: [{ orient: "v", x: 0, y: 0, w: 0.4, h: 0.5, color: "#dc3b3b", alpha: 1, label: "REINFORCE" }] })] };
    const bar = toPlotly(spec, { dark: false }).data.find((t) => t._role === "bar");
    assert.ok(bar.marker.cornerradius >= 2);
    assert.strictEqual(bar.marker.color[0], "rgba(220,59,59,1)");
  },
  "phones: a one-row legend sits right under the plot, not 200 px below it"() {
    const bars = [0, 1, 2].map((i) => ({ orient: "v", x: i, y: 0, w: 0.4, h: 0.1, color: "#dc3b3b", alpha: 1, label: "every reward +1" }))
      .concat([0, 1, 2].map((i) => ({ orient: "v", x: i + 0.4, y: 0, w: 0.4, h: -0.1, color: "#f2a3a3", alpha: 1, label: "every reward -1" })));
    const spec = { size: [8.5, 3.6], axes: [axes({ bars, ylim: [-0.2, 0.2] })] };
    const { layout } = toPlotly(spec, { dark: false, narrow: true });
    assert.ok(layout.margin.b <= 90, `bottom margin ${layout.margin.b}px for one legend row`);
    const many = { size: [8.5, 3.6], axes: [axes({ lines: ["REINFORCE", "PPO-Simplified", "GRPO", "IS", "TIS", "CISPO", "IcePop"].map((l) => line({ label: l })) })] };
    const twoRows = toPlotly(many, { dark: false, narrow: true }).layout.margin.b;
    assert.ok(twoRows >= layout.margin.b + 26, `two legend rows get a row more room (${twoRows}px vs ${layout.margin.b}px)`);
  },
  "value labels keep clear of the 'pushed up' and 'pushed down' corner labels"() {
    const lim = 0.13;
    const spec = { size: [8.5, 3.6], axes: [axes({ ylim: [-lim * 1.05, lim * 1.05],
      bars: [{ orient: "v", x: 0, y: 0, w: 0.3, h: 0.12, color: "#526174", alpha: 1, label: "true update" },
             { orient: "v", x: 1, y: 0, w: 0.3, h: -0.12, color: "#526174", alpha: 1, label: "true update" }],
      texts: [{ text: "+0.12", x: 0, y: 0.125, ref: "data", size: 6, color: "#526174", ha: "center", va: "bottom" },
              { text: "-0.12", x: 1, y: -0.125, ref: "data", size: 6, color: "#526174", ha: "center", va: "top" },
              { text: "pushed up", x: -0.45, y: lim * 0.85, ref: "data", size: 8, color: "dimgray", ha: "left", va: "bottom" },
              { text: "pushed down", x: -0.45, y: -lim * 0.92, ref: "data", size: 8, color: "dimgray", ha: "left", va: "bottom" }] })] };
    const { layout } = toPlotly(spec, { dark: false });
    const [lo, hi] = layout.yaxis.range, frac = (y) => (y - lo) / (hi - lo);
    const up = layout.annotations.find((a) => a.text === "pushed up"), down = layout.annotations.find((a) => a.text === "pushed down");
    const at = (a) => (a.yref.endsWith("domain") ? a.y : frac(a.y));
    assert.ok(at(up) - frac(0.125) >= 0.12, `"pushed up" at ${at(up).toFixed(2)}, the value label at ${frac(0.125).toFixed(2)}`);
    assert.ok(frac(-0.125) - at(down) >= 0.12, `"pushed down" at ${at(down).toFixed(2)}, the value label at ${frac(-0.125).toFixed(2)}`);
  },
  "chart text is never smaller than 11 px"() {
    const spec = { size: [8, 4], axes: [axes({ texts: [{ text: "r_v = 0.91", x: 0.5, y: 0.5, ref: "data", size: 6, color: "#333", ha: "center", va: "bottom" }] })] };
    const a = toPlotly(spec, { dark: false }).layout.annotations.find((x) => x.text === "r_v = 0.91");
    assert.ok(a.font.size >= 11, `font ${a.font.size}px`);
  },
  "no Plotly toolbar over the charts"() {
    assert.strictEqual(CONFIG.displayModeBar, false);
  },
  "endLabels: a noisy line is labelled at the level it ends at, not at its last spike"() {
    const n = 600, y = Array.from({ length: n }, (_, i) => (i >= n - 30 ? (i === n - 1 ? 0.9 : 0.4) : 0.2));
    const traces = [{ _role: "line", name: "noisy", x: y.map((_, i) => i), y, line: { color: "#f00" }, xaxis: "x", yaxis: "y" },
                    { _role: "line", name: "flat", x: [0, n - 1], y: [0, 0], line: { color: "#00f" }, xaxis: "x", yaxis: "y" }];
    const noisy = endLabels(traces, [0, 1], 400).find((a) => a.text.includes("noisy"));
    assert.ok(Math.abs(noisy.y - 0.4) < 0.05, `label at ${noisy.y}, the line ends around 0.4`);
  },
  "chart text: π is bold, only the trainer and sampler subscripts are coloured"() {
    const spec = { size: [8, 4], axes: [axes({ xlabel: "ratio π<sub>trainer</sub>/π<sub>sampler</sub> and π<sub>old</sub>",
                                               lines: [line({ label: "IS", y: [0, 0.2] })] })] };
    const light = toPlotly(spec, { dark: false }).layout.xaxis.title.text;
    assert.ok(light.includes('<b>π</b><sub><span style="color:#1f5faa">trainer</span></sub>'), light);
    assert.ok(light.includes('<b>π</b><sub><span style="color:#b45309">sampler</span></sub>'), light);
    assert.ok(light.includes("<b>π</b><sub>old</sub>"), light);
    const dark = toPlotly(spec, { dark: true }).layout.xaxis.title.text;
    assert.ok(dark.includes('<b>π</b><sub><span style="color:#82b4ff">trainer</span></sub>'), dark);
  },
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + e.message); }
}
console.log(`${Object.keys(tests).length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
