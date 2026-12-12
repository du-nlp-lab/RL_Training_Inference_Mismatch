/* Interactive plots. Every notebook plot carries the data it was drawn from (website/plot_export.py); here it is
   redrawn with Plotly: curves draw themselves in when they scroll into view, hovering shows exact values, clicking
   a legend entry hides or shows a method. Without JavaScript, or if anything fails, the original PNG stays. */
(function (root) {
  "use strict";

  var THEMES = {
    light: { text: "#334155", muted: "#64748b", grid: "rgba(15, 42, 74, 0.08)", axis: "#cbd5e1", hoverbg: "#ffffff", hoverborder: "#e2e8f0" },
    dark: { text: "#dbe3ee", muted: "#94a3b8", grid: "rgba(148, 163, 184, 0.14)", axis: "#334155", hoverbg: "#111c31", hoverborder: "#24324a" },
  };
  var FONT = "'IBM Plex Sans Variable', 'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif";

  function rgba(hex, a) {
    var n = parseInt(hex.slice(1), 16);
    return "rgba(" + (n >> 16 & 255) + "," + (n >> 8 & 255) + "," + (n & 255) + "," + (a == null ? 1 : a) + ")";
  }
  function isGray(hex) {
    var n = parseInt(hex.slice(1), 16), r = n >> 16 & 255, g = n >> 8 & 255, b = n & 255;
    return Math.max(r, g, b) - Math.min(r, g, b) < 12;
  }
  function compact(o) {
    Object.keys(o).forEach(function (k) { if (o[k] === undefined) delete o[k]; });
    return o;
  }
  function wrap(text, width) {
    var words = String(text).split(/\s+/), lines = [], cur = "";
    words.forEach(function (w) {
      if (cur && (cur + " " + w).length > width) { lines.push(cur); cur = w; } else { cur = cur ? cur + " " + w : w; }
    });
    if (cur) lines.push(cur);
    return lines;
  }
  function axisName(kind, k) { return kind + (k ? k + 1 : ""); }        // xaxis, xaxis2, ...
  function axisRef(kind, k) { return kind + (k ? k + 1 : ""); }          // x, x2, ...

  /* spec (from plot_export.figure_spec) -> { data, layout } for Plotly. Pure: no DOM, testable in Node. */
  function toPlotly(spec, opts) {
    var th = THEMES[opts && opts.dark ? "dark" : "light"];
    var data = [], shapes = [], annotations = [], showLegend = false, seen = {};
    var titleLines = 0;
    var narrow = !!(opts && opts.narrow);
    var stacked = narrow && (spec.axes || []).length > 1;
    var ax = spec.axes || [];
    var xs = [], ys = [];
    ax.forEach(function (a) { xs.push(a.domain[0], a.domain[1]); ys.push(a.domain[2], a.domain[3]); });
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    function nx(v) { return x1 > x0 ? (v - x0) / (x1 - x0) : v; }
    function ny(v) { return y1 > y0 ? (v - y0) / (y1 - y0) : v; }
    var layout = {
      font: { family: FONT, size: 12, color: th.text },
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      margin: { l: 64, r: 18, t: 34, b: 52 },
      hoverlabel: { bgcolor: th.hoverbg, bordercolor: th.hoverborder, font: { family: FONT, size: 12, color: th.text } },
      legend: { orientation: "h", x: 0, xanchor: "left", y: -0.2, yanchor: "top", font: { size: 11.5 },
                bgcolor: "rgba(0,0,0,0)", itemclick: "toggle", itemdoubleclick: "toggleothers" },
      hovermode: "closest", dragmode: false, bargap: 0.25,
      modebar: { bgcolor: "rgba(0,0,0,0)", color: th.muted, activecolor: th.text, orientation: "v" },
    };

    ax.forEach(function (a, k) {
      var xr = axisRef("x", k), yr = axisRef("y", k);
      var gap = ax.length > 1 ? 0.035 : 0;
      var xa = { domain: [Math.max(0, nx(a.domain[0]) + gap), Math.min(1, nx(a.domain[1]) - gap)], anchor: yr,
                 title: { text: a.xlabel || "", font: { size: 12, color: th.muted }, standoff: 8 },
                 type: a.xscale === "log" ? "log" : "linear", gridcolor: th.grid, zeroline: false,
                 linecolor: th.axis, showline: true, ticks: "outside", tickcolor: th.axis, ticklen: 4, automargin: true };
      var ya = { domain: [ny(a.domain[2]), ny(a.domain[3])], anchor: xr,
                 title: { text: a.ylabel || "", font: { size: 12, color: th.muted }, standoff: 8 },
                 type: a.yscale === "log" ? "log" : "linear", gridcolor: th.grid, zeroline: false,
                 linecolor: th.axis, showline: true, ticks: "outside", tickcolor: th.axis, ticklen: 4, automargin: true };
      function range(lim, scale) {
        if (!lim || lim[0] == null || lim[1] == null) return undefined;
        return scale === "log" ? [Math.log10(lim[0]), Math.log10(lim[1])] : [lim[0], lim[1]];
      }
      xa.range = range(a.xlim, a.xscale); ya.range = range(a.ylim, a.yscale);
      if (stacked) {                            // phones: subplots one above the other, full width
        var n = ax.length, gap = 0.3, h = (1 - gap * (n - 1)) / n, top = 1 - k * (h + gap);
        xa.domain = [0, 1]; ya.domain = [top - h, top];
      }
      if (narrow) { xa.tickangle = 0; xa.tickfont = { size: 10 }; ya.tickfont = { size: 10 }; }
      if (a.xticks) { xa.tickvals = a.xticks.map(function (t) { return t[0]; }); xa.ticktext = a.xticks.map(function (t) { return t[1].replace(/\n/g, "<br>"); }); }
      if (a.yticks) { ya.tickvals = a.yticks.map(function (t) { return t[0]; }); ya.ticktext = a.yticks.map(function (t) { return t[1].replace(/\n/g, "<br>"); }); }
      layout[axisName("xaxis", k)] = xa;
      layout[axisName("yaxis", k)] = ya;
      if (a.title) {
        // about 100 bold characters fit across the whole chart (about 40 on a phone): wrap to the subplot's share
        var lines = wrap(a.title, Math.max(18, Math.floor((xa.domain[1] - xa.domain[0]) * (narrow ? 40 : 100))));
        titleLines = Math.max(titleLines, lines.length);
        annotations.push({ text: "<b>" + lines.join("<br>") + "</b>", xref: "paper", yref: "paper", x: (xa.domain[0] + xa.domain[1]) / 2,
                           y: ya.domain[1], xanchor: "center", yanchor: "bottom", yshift: 8, showarrow: false, font: { size: 13.5, color: th.text } });
      }
      function legendFor(label) {
        if (!label || !a.legend) return false;
        if (seen[label]) return false;
        seen[label] = true; showLegend = true;
        return true;
      }
      var tickLabel = function (ticks, v) {
        if (!ticks) return null;
        for (var i = 0; i < ticks.length; i++) if (Math.abs(ticks[i][0] - v) < 1e-6) return ticks[i][1].replace(/\n/g, " ");
        return null;
      };

      (a.fills || []).forEach(function (f) {
        data.push({ type: "scatter", mode: "lines", x: f.x, y: f.y, fill: "toself", fillcolor: rgba(f.color, f.alpha),
                    line: { width: 0 }, hoverinfo: "skip", showlegend: false, xaxis: xr, yaxis: yr, _role: "fill" });
      });

      (a.lines || []).forEach(function (l) {
        if (l.ref === "data") {
          var marker = l.marker ? { symbol: l.marker, size: 7, color: l.color, line: { color: "#fff", width: 1 } } : undefined;
          data.push({ type: "scatter", mode: l.visible_line === false ? "markers" : (marker ? "lines+markers" : "lines"),
                      x: l.x, y: l.y, name: l.label || "", legendgroup: l.label || undefined,
                      showlegend: legendFor(l.label), opacity: l.alpha,
                      line: { color: l.color, width: Math.max(1, l.width * 1.15), dash: l.dash, shape: "linear" }, marker: marker,
                      hovertemplate: l.label ? "<b>" + l.label + "</b><br>%{x}: %{y:.3f}<extra></extra>" : "%{x}: %{y:.3f}<extra></extra>",
                      hoverinfo: l.label ? undefined : "skip",
                      xaxis: xr, yaxis: yr, _role: "line" });
          return;
        }
        var vertical = l.ref === "xaxes";
        shapes.push({ type: "line", layer: "above", xref: vertical ? xr : xr + " domain", yref: vertical ? yr + " domain" : yr,
                      x0: vertical ? l.x[0] : l.x[0], x1: vertical ? l.x[0] : l.x[1],
                      y0: vertical ? l.y[0] : l.y[0], y1: vertical ? l.y[1] : l.y[0],
                      line: { color: isGray(l.color) ? th.muted : l.color, width: l.width, dash: l.dash }, opacity: l.alpha });
        if (l.label && legendFor(l.label)) {
          data.push({ type: "scatter", mode: "lines", x: [null], y: [null], name: l.label, showlegend: true,
                      line: { color: l.color, width: l.width, dash: l.dash }, hoverinfo: "skip", xaxis: xr, yaxis: yr, _role: "legend" });
        }
      });

      var groups = {}, order = [];
      (a.bars || []).forEach(function (b) {
        var key = (b.label || "") + "|" + b.orient;
        if (!groups[key]) { groups[key] = []; order.push(key); }
        groups[key].push(b);
      });
      order.forEach(function (key) {
        var bars = groups[key], b0 = bars[0], v = b0.orient === "v";
        var names = bars.map(function (b) { return tickLabel(v ? a.xticks : a.yticks, v ? b.x : b.y) || ""; });
        var colors = bars.map(function (b) { return rgba(b.color, b.alpha); });
        var t = { type: "bar", orientation: b0.orient, name: b0.label || "", legendgroup: b0.label || undefined,
                  showlegend: legendFor(b0.label), xaxis: xr, yaxis: yr, _role: "bar",
                  marker: { color: colors, line: { color: colors, width: 0 } }, customdata: names };
        if (v) {
          t.x = bars.map(function (b) { return b.x; }); t.y = bars.map(function (b) { return b.h; });
          t.base = bars.map(function (b) { return b.y; }); t.width = bars.map(function (b) { return Math.abs(b.w); });
          t.hovertemplate = (b0.label ? "<b>" + b0.label + "</b><br>" : "") + "%{customdata}: %{y:.3f}<extra></extra>";
        } else {
          t.y = bars.map(function (b) { return b.y; }); t.x = bars.map(function (b) { return b.w; });
          t.base = bars.map(function (b) { return b.x; }); t.width = bars.map(function (b) { return Math.abs(b.h); });
          t.hovertemplate = (b0.label ? "<b>" + b0.label + "</b><br>" : "") + "<b>%{customdata}</b>: %{x:.3f}<extra></extra>";
        }
        data.push(t);
      });

      (a.spans || []).forEach(function (s) {
        var vx = s.axis === "x";
        shapes.push({ type: "rect", layer: "below", line: { width: 0 }, fillcolor: rgba(s.color, Math.max(s.alpha, 0.05)),
                      xref: vx ? xr : xr + " domain", yref: vx ? yr + " domain" : yr,
                      x0: vx ? s.lo : 0, x1: vx ? s.hi : 1, y0: vx ? 0 : s.lo, y1: vx ? 1 : s.hi });
      });

      (a.texts || []).forEach(function (t) {
        if (narrow && t.size < 7.5) return;        // phones: per-bar value labels would collide (hover shows them)
        var data_ = t.ref === "data";
        annotations.push({ text: (t.bold ? "<b>" : "") + t.text.replace(/\n/g, "<br>") + (t.bold ? "</b>" : ""),
                           xref: data_ ? xr : xr + " domain", yref: data_ ? yr : yr + " domain",
                           x: a.xscale === "log" && data_ ? Math.log10(t.x) : t.x,
                           y: a.yscale === "log" && data_ ? Math.log10(t.y) : t.y,
                           showarrow: false, textangle: -(t.rotation || 0),
                           xanchor: t.ha === "center" ? "center" : t.ha === "right" ? "right" : "left",
                           yanchor: t.va === "top" ? "top" : t.va === "center" ? "middle" : "bottom",
                           font: { size: Math.max(9, t.size * 1.25), color: isGray(t.color) ? th.muted : t.color } });
      });
    });

    var lineCount = data.filter(function (t) { return t._role === "line"; }).length;
    if (lineCount >= 2 && !data.some(function (t) { return t._role === "bar"; })) layout.hovermode = "x unified";
    // Plotly treats a key that exists as set, even when its value is undefined (and then fails inside it)
    data.forEach(compact);
    Object.keys(layout).forEach(function (k) { if (/^[xy]axis\d*$/.test(k)) compact(layout[k]); });
    layout.showlegend = showLegend;
    layout.shapes = shapes;
    layout.annotations = annotations;
    if (!showLegend) layout.margin.b = 48;
    if (titleLines > 1) layout.margin.t += 18 * (titleLines - 1);
    if (stacked) layout.meta = { stacked: ax.length };
    if (narrow) {                               // phones: the legend gets its own rows under the x-axis title
      layout.legend.yref = "container"; layout.legend.y = 0; layout.legend.yanchor = "bottom";
      layout.margin.b = showLegend ? 132 : 56; layout.margin.l = 52; layout.margin.r = 8;
    }
    return { data: data, layout: layout };
  }

  /* Draw-in animation, as data. startState: what is drawn first (each line's first 2 points, bars at 0, bands
     invisible); the full values are kept in __x/__y/__v. revealFrame(start, e): the restyle payloads at progress
     e in [0, 1]: lines grow left to right, bars grow from their base, bands fade in. */
  function startState(data) {
    return data.map(function (t) {
      var c = Object.assign({}, t);
      if (t._role === "line" && t.x.length > 2) { c.__x = t.x; c.__y = t.y; c.x = t.x.slice(0, 2); c.y = t.y.slice(0, 2); }
      if (t._role === "bar") { var k = t.orientation === "h" ? "x" : "y"; c.__k = k; c.__v = t[k]; c[k] = t[k].map(function () { return 0; }); }
      if (t._role === "fill") c.opacity = 0;
      return c;
    });
  }
  function revealFrame(start, e) {
    var out = { lines: { idx: [], x: [], y: [] }, bars: [], fills: { idx: [], opacity: e } };
    start.forEach(function (t, i) {
      if (t.__x) {
        var n = Math.max(2, Math.ceil(t.__x.length * e));
        out.lines.idx.push(i); out.lines.x.push(t.__x.slice(0, n)); out.lines.y.push(t.__y.slice(0, n));
      } else if (t.__v) {
        out.bars.push({ i: i, key: t.__k, values: t.__v.map(function (v) { return v * e; }) });
      } else if (t._role === "fill") {
        out.fills.idx.push(i);
      }
    });
    return out;
  }

  if (typeof module === "object" && module.exports) {
    module.exports = { toPlotly: toPlotly, startState: startState, revealFrame: revealFrame };
    return;
  }

  root.TIMCharts = { toPlotly: toPlotly };      // for debugging in the browser console

  /* ── in the browser ─────────────────────────────────────────────────────────────────────────── */
  var doc = root.document, html = doc.documentElement;
  var reduceMotion = root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var plotlyPromise = null;
  function loadPlotly() {
    if (root.Plotly) return Promise.resolve(root.Plotly);
    if (plotlyPromise) return plotlyPromise;
    var src = doc.querySelector("script[data-plotly-src]");
    if (!src) return Promise.reject(new Error("no Plotly source"));
    plotlyPromise = new Promise(function (resolve, reject) {
      var s = doc.createElement("script");
      s.src = src.getAttribute("data-plotly-src");
      s.onload = function () { root.Plotly ? resolve(root.Plotly) : reject(new Error("Plotly missing")); };
      s.onerror = reject;
      doc.head.appendChild(s);
    });
    return plotlyPromise;
  }
  function dark() { return html.getAttribute("data-theme") === "dark"; }

  var charts = [];
  var CONFIG = { responsive: true, displaylogo: false, scrollZoom: false,
                 // the page scrolls over the charts, so no zoom/pan tools: only "download as PNG" and "reset"
                 modeBarButtons: [["toImage", "resetScale2d"]],
                 toImageButtonOptions: { format: "png", scale: 2 } };

  function narrow(el) { return (el.clientWidth || 720) < 560; }
  function heightFor(box, spec, meta) {
    var w = box.clientWidth || 720, s = spec.size || [8, 4];
    if (meta && meta.stacked) return Math.round(meta.stacked * Math.max(250, w * 0.66) / 0.7 + 150);
    if (w < 560) return Math.round(Math.max(330, w * 0.8) + 120);
    var h = w * (s[1] / s[0]) + 70;
    return Math.round(Math.max(300, Math.min(h, 560)));
  }

  function animate(Plotly, box, start) {
    var t0 = null, D = 1100;
    var ease = function (t) { return 1 - Math.pow(1 - t, 3); };
    return new Promise(function (resolve) {
      function frame(ts) {
        if (t0 === null) t0 = ts;
        var p = Math.min(1, (ts - t0) / D), f = revealFrame(start, ease(p));
        if (f.lines.idx.length) Plotly.restyle(box, { x: f.lines.x, y: f.lines.y }, f.lines.idx);
        f.bars.forEach(function (b) { var u = {}; u[b.key] = [b.values]; Plotly.restyle(box, u, [b.i]); });
        if (f.fills.idx.length) Plotly.restyle(box, { opacity: f.fills.opacity }, f.fills.idx);
        if (p < 1) root.requestAnimationFrame(frame); else resolve();
      }
      root.requestAnimationFrame(frame);
    });
  }

  function draw(entry) {
    if (entry.drawn) return;
    entry.drawn = true;
    loadPlotly().then(function (Plotly) {
      var fig = toPlotly(entry.spec, { dark: dark(), narrow: narrow(entry.el) });
      var box = doc.createElement("div");
      box.className = "chart-box";
      box.setAttribute("role", "img");
      box.setAttribute("aria-label", (entry.img && entry.img.alt) || "Interactive plot");
      entry.el.insertBefore(box, entry.el.firstChild);
      fig.layout.height = heightFor(entry.el, entry.spec, fig.layout.meta);
      box.style.height = fig.layout.height + "px";   // responsive Plotly sizes itself to its container
      var initial = reduceMotion ? fig.data : startState(fig.data);
      return Plotly.newPlot(box, initial, fig.layout, CONFIG).then(function () {
        entry.el.classList.add("chart-ready");
        entry.box = box;
        if (!reduceMotion) return animate(Plotly, box, initial);
      });
    }).catch(function (e) {
      if (root.console) root.console.warn("chart shown as a picture instead (could not draw it):", e);
      entry.el.classList.remove("chart-ready");             // keep the PNG
      var box = entry.el.querySelector(".chart-box");
      if (box) box.remove();
    });
  }

  function retheme() {
    if (!root.Plotly) return;
    charts.forEach(function (c) {
      if (!c.box) return;
      var fig = toPlotly(c.spec, { dark: dark(), narrow: narrow(c.el) });
      var lay = { font: fig.layout.font, hoverlabel: fig.layout.hoverlabel, shapes: fig.layout.shapes, annotations: fig.layout.annotations };
      Object.keys(fig.layout).forEach(function (k) { if (/^[xy]axis\d*$/.test(k)) {
        ["gridcolor", "linecolor", "tickcolor"].forEach(function (p) { lay[k + "." + p] = fig.layout[k][p]; });
        lay[k + ".title.font.color"] = fig.layout[k].title.font.color;
      } });
      root.Plotly.relayout(c.box, lay);
    });
  }

  function init() {
    var figs = doc.querySelectorAll("figure.output-chart");
    if (!figs.length) return;
    Array.prototype.forEach.call(figs, function (el) {
      var node = el.querySelector("script.chart-spec");
      try { charts.push({ el: el, img: el.querySelector("img"), spec: JSON.parse(node.textContent), drawn: false }); }
      catch (e) { /* keep the PNG */ }
    });
    if (!("IntersectionObserver" in root)) { charts.forEach(draw); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var c = charts.find(function (x) { return x.el === en.target; });
        if (c) { io.unobserve(en.target); draw(c); }
      });
    }, { rootMargin: "0px 0px -12% 0px", threshold: 0.15 });
    charts.forEach(function (c) { io.observe(c.el); });
    // fetch Plotly while the reader is still in the introduction, so the first chart is ready in time
    var idle = root.requestIdleCallback || function (fn) { return setTimeout(fn, 1500); };
    root.addEventListener("load", function () { idle(function () { loadPlotly().catch(function () {}); }); });
    new MutationObserver(retheme).observe(html, { attributes: true, attributeFilter: ["data-theme"] });
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", init); else init();
})(typeof window !== "undefined" ? window : this);
