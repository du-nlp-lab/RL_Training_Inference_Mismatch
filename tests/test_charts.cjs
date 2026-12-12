// Tests for website/static/js/charts.js: the plot spec (from website/plot_export.py) -> Plotly data + layout.
// Run: node tests/test_charts.cjs
"use strict";
const assert = require("assert");
const path = require("path");
const { toPlotly, startState, revealFrame } = require(path.join(__dirname, "..", "website", "static", "js", "charts.js"));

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
      lines: [line({ label: "TIS" }), line({ label: "IS", color: "#d4a017" })],
      bars: [{ orient: "v", x: 0, y: 0, w: 0.4, h: 0.5, color: "#008080", alpha: 1, label: "true update" },
             { orient: "v", x: 1, y: 0, w: 0.4, h: -0.2, color: "#008080", alpha: 1, label: "true update" }],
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
      bars: [{ orient: "h", x: 0, y: 0, w: 0.8, h: 0.6, color: "#2ca02c", alpha: 1, label: null }] })] };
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
    assert.ok(layout.yaxis.domain[0] - layout.yaxis2.domain[1] >= 0.25, "room for an axis title and the next title");
  },

  "narrow screens: legend below everything, no tiny value labels, flat category labels"() {
    const spec = { size: [8, 4], axes: [axes({ xticks: [[0, "token 0\nR=1.0"]],
      texts: [{ x: 0, y: 0.1, ref: "data", text: "+0.12", color: "#696969", size: 7, ha: "center", va: "bottom", rotation: 0, bold: false },
              { x: 0, y: 0.9, ref: "data", text: "pushed up", color: "#2ca02c", size: 8, ha: "left", va: "bottom", rotation: 0, bold: false }] })] };
    const { layout } = toPlotly(spec, { dark: false, narrow: true });
    assert.strictEqual(layout.legend.yref, "container");
    assert.deepStrictEqual(layout.annotations.map((a) => a.text), ["pushed up"]);
    assert.strictEqual(layout.xaxis.tickangle, 0);
  },

  "narrow screens wrap a long single title"() {
    const spec = { size: [8, 4], axes: [axes({ title: "IS recovers the true update exactly (on average)" })] };
    assert.ok(!toPlotly(spec, { dark: false }).layout.annotations[0].text.includes("<br>"), "fits on a desktop");
    assert.ok(toPlotly(spec, { dark: false, narrow: true }).layout.annotations[0].text.includes("<br>"), "wraps on a phone");
  },

  "dark theme uses light text"() {
    const spec = { size: [8, 4], axes: [axes({})] };
    const light = toPlotly(spec, { dark: false }).layout.font.color;
    const dark = toPlotly(spec, { dark: true }).layout.font.color;
    assert.notStrictEqual(light, dark);
    assert.ok(parseInt(dark.slice(1, 3), 16) > 0x99, "dark-mode text is light");
  },
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + e.message); }
}
console.log(`${Object.keys(tests).length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
