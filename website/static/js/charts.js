/* Interactive plots. Every notebook plot carries the data it was drawn from (website/plot_export.py); here it is
   redrawn with Plotly: curves draw themselves in when they scroll into view, hovering shows exact values, clicking
   a legend entry hides or shows a method. Without JavaScript, or if anything fails, the original PNG stays. */
(function (root) {
  "use strict";

  var THEMES = {
    light: { text: "#334155", muted: "#64748b", grid: "rgba(15, 42, 74, 0.07)", axis: "#cbd5e1", hoverbg: "#ffffff", hoverborder: "#e2e8f0" },
    dark: { text: "#dbe3ee", muted: "#94a3b8", grid: "rgba(148, 163, 184, 0.12)", axis: "#334155", hoverbg: "#111c31", hoverborder: "#24324a" },
  };
  // The notebook's colours (COLORS in its plotting cell) are the light theme's; this maps each one to its dark step.
  // Blue and orange mean only the trainer and the sampler, gray and black "no mismatch", red "mismatch, not fixed";
  // every method has its own colour. Checked: series that share a chart stay apart, also for colour-blind readers.
  var DARK = {
    "#1f5faa": "#82b4ff", "#b45309": "#ffab66",   // trainer, sampler (as in the equations)
    "#526174": "#8c9bb0", "#111827": "#f1f5f9",   // no mismatch: on-policy REINFORCE and the true update, GRPO
    "#dc3b3b": "#ef5f5f", "#f2a3a3": "#8f4a4f",   // the mismatch, not fixed (and a lighter second series)
    "#a8a400": "#d2cf4a", "#cf9400": "#efb93f",   // PPO-Simplified, IS
    "#0b7a24": "#2a9d48", "#ec7fb5": "#ffaad2",   // TIS, CISPO
    "#b526c2": "#d25be0", "#10b9a6": "#3fe0cd",   // IcePop, Score Centering
    "#6d4bd8": "#8f75f0",                         // SC + TIS
  };
  function paletteFor(hex, dark) { return dark && DARK[String(hex).toLowerCase()] || hex; }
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
  var MIN_TEXT = 11;                           // px: no chart text is smaller (value labels, corner labels)
  function visibleLength(t) { return t.replace(/<[^>]+>/g, "").length; }   // <sub> markup takes no room
  function wrap(text, width) {
    var raw = String(text).split(/\s+/), words = [], lines = [], cur = "";
    for (var i = 0; i < raw.length; i++) {   // a lone operator ("-", "=", "+", "/") stays with the next word
      if (/^[-\u2212=+\/]$/.test(raw[i]) && i + 1 < raw.length) { words.push(raw[i] + " " + raw[i + 1]); i++; }
      else words.push(raw[i]);
    }
    words.forEach(function (w) {
      if (cur && visibleLength(cur + " " + w) > width) { lines.push(cur); cur = w; } else { cur = cur ? cur + " " + w : w; }
    });
    if (cur) lines.push(cur);
    return lines;
  }
  function axisName(kind, k) { return kind + (k ? k + 1 : ""); }        // xaxis, xaxis2, ...
  function axisRef(kind, k) { return kind + (k ? k + 1 : ""); }          // x, x2, ...

  /* spec (from plot_export.figure_spec) -> { data, layout } for Plotly. Pure: no DOM, testable in Node. */
  /* Direct labels at the end of each named line, pushed apart so they never overlap (>= 14 px). */
  function endLabels(traces, yrange, plotPx, textColor) {
    var gap = 14 / Math.max(1, plotPx) * Math.abs(yrange[1] - yrange[0]);
    var ends = [];
    traces.forEach(function (t) {
      if (t._role !== "line" || !t.name) return;
      // the label sits at the level the line ends at: the mean of its last 3% of points (one point for a short
      // curve), so a noisy line is not labelled at its last spike
      var last = [];
      for (var i = 0; i < t.x.length; i++) if (t.x[i] != null && t.y[i] != null) last.push(i);
      if (!last.length) return;
      var k = Math.max(1, Math.round(last.length * 0.03)), tail = last.slice(-k), sum = 0;
      tail.forEach(function (j) { sum += t.y[j]; });
      ends.push({ t: t, x: t.x[last[last.length - 1]], y: sum / tail.length });
    });
    ends.sort(function (a, b) { return a.y - b.y; });
    for (var i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < gap) ends[i].y = ends[i - 1].y + gap;
    var over = ends.length ? ends[ends.length - 1].y - Math.max(yrange[0], yrange[1]) : 0;
    if (over > 0) ends.forEach(function (e) { e.y -= over; });           // keep the top label inside the plot
    return ends.map(function (e) {
      return { _end: true, text: '<span style="color:' + e.t.line.color + '">\u2501</span> ' + e.t.name,
               x: e.x, y: e.y, xref: e.t.xaxis, yref: e.t.yaxis, xanchor: "left", yanchor: "middle", xshift: 6,
               showarrow: false, align: "left", font: { size: 13, color: textColor || "#334155" } };
    });
  }

  // π in chart text is bold, as in the equations; the subscripts trainer and sampler wear their colours
  // (--eq-learner, --eq-sampler in site.css, light | dark): Plotly draws SVG text, so the values are written here
  var POLICY_INK = { trainer: ["#1f5faa", "#82b4ff"], sampler: ["#b45309", "#ffab66"] };
  function colorPolicies(o, dark) {
    if (typeof o === "string") {
      return o.replace(/π<sub>(trainer|sampler|old)<\/sub>/g, function (m, who) {   // π bold, the subscript coloured
        return who === "old" ? "<b>π</b><sub>old</sub>"
          : '<b>π</b><sub><span style="color:' + POLICY_INK[who][dark ? 1 : 0] + '">' + who + "</span></sub>";
      });
    }
    if (Array.isArray(o)) return o.map(function (v) { return colorPolicies(v, dark); });
    if (o && typeof o === "object") {
      Object.keys(o).forEach(function (k) { o[k] = colorPolicies(o[k], dark); });
    }
    return o;
  }

  function toPlotly(spec, opts) {
    var isDark = !!(opts && opts.dark);
    var th = THEMES[isDark ? "dark" : "light"];
    var col = function (c) { return paletteFor(c, isDark); };
    var replay = false;
    var data = [], shapes = [], annotations = [], showLegend = false, seen = {};
    var titleLines = 0;
    var narrow = !!(opts && opts.narrow);
    var stacked = narrow && (spec.axes || []).length > 1;
    var ax = spec.axes || [];
    // phones: panels one above the other, sized in pixels (a curve panel is taller than a bars-only one)
    var STACK_GAP = 100, panelPx = ax.map(function (a) {
      var curve = (a.fills || []).length || (a.lines || []).some(function (l) { return l.ref === "data"; });
      return curve ? 260 : 170;
    });
    var stackPx = panelPx.reduce(function (s, v) { return s + v; }, 0) + STACK_GAP * Math.max(0, ax.length - 1);
    var xs = [], ys = [];
    ax.forEach(function (a) { xs.push(a.domain[0], a.domain[1]); ys.push(a.domain[2], a.domain[3]); });
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    function nx(v) { return x1 > x0 ? (v - x0) / (x1 - x0) : v; }
    function ny(v) { return y1 > y0 ? (v - y0) / (y1 - y0) : v; }
    var layout = {
      font: { family: FONT, size: 13.5, color: th.text },
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      margin: { l: 68, r: 18, t: 42, b: 58 },
      hoverlabel: { bgcolor: th.hoverbg, bordercolor: th.hoverborder, font: { family: FONT, size: 13.5, color: th.text } },
      legend: { orientation: "h", x: 0, xanchor: "left", y: -0.2, yanchor: "top", font: { size: narrow ? 12.5 : 13.5 },
                bgcolor: "rgba(0,0,0,0)", itemclick: "toggle", itemdoubleclick: "toggleothers" },
      hovermode: "closest", dragmode: false, bargap: 0.25,
      modebar: { bgcolor: "rgba(0,0,0,0)", color: th.muted, activecolor: th.text, orientation: "v" },
    };

    ax.forEach(function (a, k) {
      var xr = axisRef("x", k), yr = axisRef("y", k);
      var gap = ax.length > 1 ? 0.035 : 0;
      var xa = { domain: [Math.max(0, nx(a.domain[0]) + gap), Math.min(1, nx(a.domain[1]) - gap)], anchor: yr,
                 title: { text: a.xlabel || "", font: { size: narrow ? 13 : 14.5, color: th.muted }, standoff: 8 },
                 type: a.xscale === "log" ? "log" : "linear", gridcolor: th.grid, zeroline: false, showgrid: true,
                 linecolor: th.axis, showline: true, ticks: "outside", tickcolor: th.axis, ticklen: 4, automargin: true,
                 tickfont: { size: narrow ? 11.5 : 13, color: th.muted } };
      var ya = { domain: [ny(a.domain[2]), ny(a.domain[3])], anchor: xr,
                 title: { text: a.ylabel || "", font: { size: narrow ? 13 : 14.5, color: th.muted }, standoff: 8 },
                 type: a.yscale === "log" ? "log" : "linear", gridcolor: th.grid, zeroline: false, showgrid: true,
                 linecolor: th.axis, showline: false, ticks: "", ticklen: 0, automargin: true,
                 tickfont: { size: narrow ? 11.5 : 13, color: th.muted } };
      function range(lim, scale) {
        if (!lim || lim[0] == null || lim[1] == null) return undefined;
        return scale === "log" ? [Math.log10(lim[0]), Math.log10(lim[1])] : [lim[0], lim[1]];
      }
      xa.range = range(a.xlim, a.xscale); ya.range = range(a.ylim, a.yscale);
      if (stacked) {                            // phones: subplots one above the other, full width
        var above = 0;
        for (var j = 0; j < k; j++) above += panelPx[j] + STACK_GAP;
        var top = 1 - above / stackPx;
        xa.domain = [0, 1]; ya.domain = [Math.max(0, top - panelPx[k] / stackPx), top];
      }
      if (narrow) { xa.tickangle = 0; xa.tickfont.size = 10; ya.tickfont.size = 10; }
      if (a.xticks) { xa.tickvals = a.xticks.map(function (t) { return t[0]; }); xa.ticktext = a.xticks.map(function (t) { return narrow && t[1].indexOf("\n") < 0 ? wrap(t[1], 16).join("<br>") : t[1].replace(/\n/g, "<br>"); }); }
      if (a.yticks) { ya.tickvals = a.yticks.map(function (t) { return t[0]; }); ya.ticktext = a.yticks.map(function (t) { return narrow && t[1].indexOf("\n") < 0 ? wrap(t[1], 16).join("<br>") : t[1].replace(/\n/g, "<br>"); }); }
      layout[axisName("xaxis", k)] = xa;
      layout[axisName("yaxis", k)] = ya;
      if (a.title) {
        // about 100 bold characters fit across the whole chart (about 40 on a phone): wrap to the subplot's share
        var lines = wrap(a.title, Math.max(18, Math.floor((xa.domain[1] - xa.domain[0]) * (narrow ? 36 : 84))));
        if (narrow && ax.length === 1) {        // phones: centred on the whole chart (long category names push the plot right)
          lines = wrap(a.title, 28);
          titleLines = Math.max(titleLines, lines.length);
          layout.title = { text: "<b>" + lines.join("<br>") + "</b>", xref: "container", x: 0.5, xanchor: "center",
                           yref: "container", y: 1, yanchor: "top", pad: { t: 10 }, font: { size: narrow ? 14.5 : 17, color: th.text } };
        } else {
          titleLines = Math.max(titleLines, lines.length);
          annotations.push({ text: "<b>" + lines.join("<br>") + "</b>", xref: "paper", yref: "paper", x: (xa.domain[0] + xa.domain[1]) / 2,
                             y: ya.domain[1], xanchor: "center", yanchor: "bottom", yshift: 8, showarrow: false, font: { size: narrow ? 14.5 : 17, color: th.text } });
        }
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

      var bands = {};                            // colour -> {x: [lo, hi]} from the seed band polygon
      (a.fills || []).forEach(function (f) {
        data.push({ type: "scatter", mode: "lines", x: f.x, y: f.y, fill: "toself",
                    fillcolor: rgba(col(f.color), Math.min(0.14, f.alpha)), line: { width: 0 },
                    hoverinfo: "skip", showlegend: false, xaxis: xr, yaxis: yr, _role: "fill" });
        var b = bands[f.color] = bands[f.color] || {};
        f.x.forEach(function (x, i) {
          var y = f.y[i]; if (x == null || y == null) return;
          b[x] = b[x] ? [Math.min(b[x][0], y), Math.max(b[x][1], y)] : [y, y];
        });
      });
      var hasBandLine = false;

      (a.lines || []).forEach(function (l) {
        if (l.ref === "data") {
          var c = isGray(l.color) ? th.muted : col(l.color);
          var marker = l.marker ? { symbol: l.marker, size: 8, color: c, line: { color: isDark ? "#111c31" : "#fff", width: 2 } } : undefined;
          var band = bands[l.color], sd = null;
          if (band && l.x.length > 2) {
            sd = l.x.map(function (x) { return band[x] ? (band[x][1] - band[x][0]) / 2 : null; });
            if (!sd.some(function (v) { return v != null; })) sd = null;
          }
          if (sd && l.x.length >= 20) hasBandLine = true;
          var name = l.label ? "<b>" + l.label + "</b>  " : "";
          data.push({ type: "scatter", mode: l.visible_line === false ? "markers" : (marker ? "lines+markers" : "lines"),
                      x: l.x, y: l.y, name: l.label || "", legendgroup: l.label || undefined,
                      showlegend: legendFor(l.label), opacity: l.alpha,
                      line: { color: c, width: l.width >= 2.5 ? 2.5 : 2, dash: l.dash, shape: "linear" }, marker: marker,
                      customdata: sd || undefined,
                      hovertemplate: sd ? name + "%{y:.2f} <span style=\"opacity:.7\">± %{customdata:.2f}</span><extra></extra>"
                                        : name + "%{y:.3f}<extra></extra>",
                      hoverinfo: l.label ? undefined : "skip",
                      xaxis: xr, yaxis: yr, _role: "line" });
          return;
        }
        var vertical = l.ref === "xaxes";
        shapes.push({ type: "line", layer: "above", xref: vertical ? xr : xr + " domain", yref: vertical ? yr + " domain" : yr,
                      x0: vertical ? l.x[0] : l.x[0], x1: vertical ? l.x[0] : l.x[1],
                      y0: vertical ? l.y[0] : l.y[0], y1: vertical ? l.y[1] : l.y[0],
                      line: { color: l.color === "#d3d3d3" ? th.axis : isGray(l.color) ? th.muted : col(l.color), width: Math.max(1.5, l.width), dash: l.dash }, opacity: l.alpha });
        if (l.label && legendFor(l.label)) {
          data.push({ type: "scatter", mode: "lines", x: [null], y: [null], name: l.label, showlegend: true,
                      line: { color: isGray(l.color) ? th.muted : col(l.color), width: 2, dash: l.dash }, hoverinfo: "skip", xaxis: xr, yaxis: yr, _role: "legend" });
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
        var colors = bars.map(function (b) { return rgba(col(b.color), b.alpha); });
        var t = { type: "bar", orientation: b0.orient, name: b0.label || "", legendgroup: b0.label || undefined,
                  showlegend: legendFor(b0.label), xaxis: xr, yaxis: yr, _role: "bar",
                  marker: { color: colors, line: { width: 0 }, cornerradius: 3 }, customdata: names };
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
        shapes.push({ type: "rect", layer: "below", line: { width: 0 }, fillcolor: rgba(col(s.color), Math.min(0.1, Math.max(s.alpha, 0.05))),
                      xref: vx ? xr : xr + " domain", yref: vx ? yr + " domain" : yr,
                      x0: vx ? s.lo : 0, x1: vx ? s.hi : 1, y0: vx ? 0 : s.lo, y1: vx ? 1 : s.hi });
      });

      // "pushed up" / "pushed down" name the two halves of a bar chart: pin them to the plot's top and bottom edge,
      // and give the bars' value labels enough room that they never run into them
      var CORNER = /^pushed (up|down)$/;
      var values = (a.texts || []).filter(function (t) { return t.ref === "data" && !CORNER.test(t.text) && !(narrow && t.size < 7.5); });
      if (a.yscale !== "log" && ya.range && values.length && (a.texts || []).some(function (t) { return CORNER.test(t.text); })) {
        var vmax = Math.max.apply(null, values.map(function (t) { return t.y; })), vmin = Math.min.apply(null, values.map(function (t) { return t.y; }));
        var lo = ya.range[0], hi = ya.range[1], ROOM = 0.18;
        for (var pass = 0; pass < 2; pass++) {
          if ((vmax - lo) / (hi - lo) > 1 - ROOM) hi = lo + (vmax - lo) / (1 - ROOM);
          if ((vmin - lo) / (hi - lo) < ROOM) lo = (vmin - ROOM * hi) / (1 - ROOM);
        }
        ya.range = [lo, hi];
      }

      (a.texts || []).forEach(function (t) {
        if (narrow && t.size < 7.5) return;        // phones: per-bar value labels would collide (hover shows them)
        var data_ = t.ref === "data";
        var corner = data_ && CORNER.exec(t.text);
        if (corner) {
          annotations.push({ text: t.text, xref: xr, yref: yr + " domain", x: t.x, y: corner[1] === "up" ? 1 : 0,
                             xanchor: "left", yanchor: corner[1] === "up" ? "top" : "bottom", yshift: corner[1] === "up" ? -2 : 2,
                             showarrow: false, font: { size: MIN_TEXT, color: th.muted } });
          return;
        }
        annotations.push({ text: (t.bold ? "<b>" : "") + t.text.replace(/\n/g, "<br>") + (t.bold ? "</b>" : ""),
                           xref: data_ ? xr : xr + " domain", yref: data_ ? yr : yr + " domain",
                           x: a.xscale === "log" && data_ ? Math.log10(t.x) : t.x,
                           y: a.yscale === "log" && data_ ? Math.log10(t.y) : t.y,
                           showarrow: false, textangle: -(t.rotation || 0),
                           xanchor: t.ha === "center" ? "center" : t.ha === "right" ? "right" : "left",
                           yanchor: t.va === "top" ? "top" : t.va === "center" ? "middle" : "bottom",
                           font: { size: Math.max(MIN_TEXT, t.size * 1.25), color: isGray(t.color) ? th.muted : col(t.color) } });
      });
      if (hasBandLine) replay = true;
      // one panel of named lines (and room for it): label each line at its end instead of a legend
      var mine = data.filter(function (t) { return t.xaxis === xr && t._role === "line" && t.name; });
      if (ax.length === 1 && !narrow && mine.length >= 2 && mine.length <= 5 && !(a.bars || []).length
          && a.yscale !== "log" && ya.range) {
        var s0 = spec.size || [8, 4];
        var est = 195;   // the plot area of a 320px-high chart (heightFor), minus title and axis: labels never collide
        endLabels(mine, ya.range, est, th.text).forEach(function (e) { annotations.push(e); });
        var longest = Math.max.apply(null, mine.map(function (t) { return t.name.length; }));
        layout.margin.r = Math.max(layout.margin.r, Math.round(24 + longest * 7.8));
        var others = data.filter(function (t) { return t.showlegend && mine.indexOf(t) === -1; });
        if (!others.length) { mine.forEach(function (t) { t.showlegend = false; }); showLegend = false; }
      }
    });

    var lineCount = data.filter(function (t) { return t._role === "line"; }).length;
    if (lineCount >= 2 && !data.some(function (t) { return t._role === "bar"; })) layout.hovermode = "x unified";
    // Plotly treats a key that exists as set, even when its value is undefined (and then fails inside it)
    data.forEach(compact);
    Object.keys(layout).forEach(function (k) { if (/^[xy]axis\d*$/.test(k)) compact(layout[k]); });
    layout.showlegend = showLegend;
    layout.shapes = shapes;
    layout.annotations = annotations;
    if (!showLegend) layout.margin.b = 56;
    else if (!narrow) {                         // the legend gets its own rows, clear of the axis title
      var chars = data.reduce(function (n, d) { return d.showlegend ? n + visibleLength(String(d.name || "")) + 7 : n; }, 0);
      var twoLineTicks = ax.some(function (a) { return (a.xticks || []).some(function (x) { return /\n|<br>/.test(String(x.label || x[1] || x)); }); });
      layout.legend.yref = "container"; layout.legend.y = 0; layout.legend.yanchor = "bottom";
      layout.margin.b = 58 + 26 * Math.ceil(chars / 105) + (twoLineTicks ? 16 : 0);
    }
    if (titleLines > 1) layout.margin.t += 22 * (titleLines - 1);
    if (stacked || replay) layout.meta = {};
    if (stacked) layout.meta.stacked = ax.length;
    if (replay) layout.meta.replay = true;
    if (narrow) {                               // phones: the legend gets its own rows under the x-axis title
      layout.legend.yref = "container"; layout.legend.y = 0; layout.legend.yanchor = "bottom";
      // the legend's rows: entries packed into the phone's width (~330 px), about 7 px a character plus the swatch
      var rowsN = 0, used = Infinity;
      data.forEach(function (d) {
        if (!d.showlegend) return;
        var w = visibleLength(String(d.name || "")) * 7 + 44;
        if (used + w > 330) { rowsN++; used = w; } else used += w;
      });
      var twoLine = ax.some(function (a) { return (a.xticks || []).some(function (x) { return /\n|<br>/.test(String(x[1] || "")); }); });
      var hasX = ax.some(function (a) { return a.xlabel; });
      layout.margin.b = showLegend ? 34 + (twoLine ? 16 : 0) + (hasX ? 24 : 0) + 26 * rowsN : 56;
      layout.margin.l = 52; layout.margin.r = 8;
    }
    if (stacked) layout.height = stackPx + layout.margin.t + layout.margin.b;
    return colorPolicies({ data: data, layout: layout }, isDark);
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

  // the page scrolls over the charts and nothing zooms, so no Plotly toolbar
  var CONFIG = { responsive: true, displaylogo: false, scrollZoom: false, displayModeBar: false };

  if (typeof module === "object" && module.exports) {
    module.exports = { toPlotly: toPlotly, startState: startState, revealFrame: revealFrame, paletteFor: paletteFor, endLabels: endLabels, CONFIG: CONFIG };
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

  function narrow(el) { return (el.clientWidth || 720) < 560; }
  function heightFor(box, spec, meta, layout) {
    var w = box.clientWidth || 720, s = spec.size || [8, 4];
    if (meta && meta.stacked && layout && layout.height) return layout.height;   // set by toPlotly in pixels
    if (w < 560) return 400;
    // every chart is about as low as the one in the opening section; only a long list of bars needs more room
    var rows = 0;
    spec.axes.forEach(function (a) { rows = Math.max(rows, a.bars.filter(function (b) { return b.orient === "h"; }).length); });
    var below = layout && layout.margin ? layout.margin.b - 58 : 0;
    return (rows > 4 ? 130 + 34 * rows : 320) + Math.max(0, below);
  }

  function animate(Plotly, box, start, D) {
    var t0 = null; D = D || 1100;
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

  // hold the chart's final height from the start, so the page does not jump when Plotly replaces the picture
  function reserve(entry) {
    try {
      var fig = toPlotly(entry.spec, { dark: dark(), narrow: narrow(entry.el) });
      entry.reserved = heightFor(entry.el, entry.spec, fig.layout.meta, fig.layout);
      entry.el.style.setProperty("--chart-h", entry.reserved + "px");
      entry.el.classList.add("chart-reserved");
    } catch (e) { /* the picture keeps its own size */ }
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
      entry.el.classList.add("chart-drawing");             // the picture goes as the chart comes: one swap, no jump
      fig.layout.height = heightFor(entry.el, entry.spec, fig.layout.meta, fig.layout);
      box.style.height = fig.layout.height + "px";   // responsive Plotly sizes itself to its container
      var initial = reduceMotion ? fig.data : startState(fig.data);
      return Plotly.newPlot(box, initial, fig.layout, CONFIG).then(function () {
        entry.el.classList.add("chart-ready");
        entry.box = box;
        entry.height = fig.layout.height;
        if (fig.layout.meta && fig.layout.meta.replay && !reduceMotion) addReplay(Plotly, entry);
        if (!reduceMotion) return animate(Plotly, box, initial);
      });
    }).catch(function (e) {
      if (root.console) root.console.warn("chart shown as a picture instead (could not draw it):", e);
      entry.el.classList.remove("chart-ready", "chart-drawing", "chart-reserved");   // keep the PNG
      var box = entry.el.querySelector(".chart-box");
      if (box) box.remove();
    });
  }

  // "Replay": redraw a training run over its steps, slower than the first draw-in
  function addReplay(Plotly, entry) {
    var b = doc.createElement("button");
    b.type = "button";
    b.className = "chart-replay";
    b.setAttribute("aria-label", "Replay the training curves");
    b.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><path d="M4 4v4.6h4.6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg><span>Replay</span>';
    b.addEventListener("click", function () {
      if (entry.playing) return;
      entry.playing = true;
      b.classList.add("is-playing");
      var fig = toPlotly(entry.spec, { dark: dark(), narrow: narrow(entry.el) });
      fig.layout.height = entry.height;
      var start = startState(fig.data);
      Plotly.react(entry.box, start, fig.layout, CONFIG).then(function () { return animate(Plotly, entry.box, start, 2600); })
        .then(function () { entry.playing = false; b.classList.remove("is-playing"); });
    });
    entry.el.appendChild(b);
  }

  // theme switch: rebuild the figure (palette, bands, labels and axes all change) without animating
  function retheme() {
    if (!root.Plotly) return;
    charts.forEach(function (c) {
      if (!c.box || c.playing) return;
      var fig = toPlotly(c.spec, { dark: dark(), narrow: narrow(c.el) });
      fig.layout.height = c.height;
      root.Plotly.react(c.box, fig.data, fig.layout, CONFIG);
    });
  }

  function init() {
    var figs = doc.querySelectorAll("figure.output-chart");
    if (!figs.length) return;
    Array.prototype.forEach.call(figs, function (el) {
      var node = el.querySelector("script.chart-spec");
      try { charts.push({ el: el, img: el.querySelector("img"), spec: JSON.parse(node.textContent), drawn: false }); }
      catch (e) { return; /* keep the PNG */ }
      reserve(charts[charts.length - 1]);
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
