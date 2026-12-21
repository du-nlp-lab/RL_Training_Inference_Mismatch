/* Interactive equation figures. The math is already on the page (KaTeX at build time, website/eqfig.py marks the
   coloured braces with data-eq-part / data-eq-label and the terms the definition boxes point at with data-eq-mark).
   This adds: hover / focus / tap on a coloured part or a definition box highlights it and dims the other parts;
   connector lines from each definition box to its term; a gentle draw-in when a figure scrolls into view; wide
   equations shrink to fit (down to a floor, then scroll sideways). Without JavaScript the figures read as they are. */
(function (root) {
  "use strict";

  // ── pure helpers (tested in tests/test_equations.cjs) ──────────────────────────────────────────────
  function fitScale(contentW, boxW, floor) {
    floor = floor == null ? 0.62 : floor;
    if (!(contentW > 0) || !(boxW > 0) || contentW <= boxW) return 1;
    return Math.max(floor, boxW / contentW);
  }

  // Side padding that keeps zero-width labels hanging past the equation inside its box, so the card grows to hold
  // them instead of scrolling. base, ink: {left, right} of the equation and of equation + labels; s: the scale.
  function labelPad(base, ink, s) {
    return { l: Math.round(Math.max(0, base.left - ink.left) * s) + 4, r: Math.round(Math.max(0, ink.right - base.right) * s) + 4 };
  }

  // The width a box gives its content (clientWidth counts the padding; the labels' room is not the equation's).
  function contentWidth(clientW, padL, padR) {
    return clientW - (parseFloat(padL) || 0) - (parseFloat(padR) || 0);
  }

  // When the draw-in (site.css) is over, in ms: labels rise at .15s + i*.12s, boxes at .35s + i*.12s, each for .5s;
  // connectors draw from .6s for .8s. After it, .eq-settled drops those delays so hover answers at once.
  function settleMs(nParts, nDefs) {
    var end = Math.max(0.15 + nParts * 0.12 + 0.5, nDefs ? Math.max(0.35 + nDefs * 0.12 + 0.5, 1.4) : 0);
    return Math.round(end * 1000);
  }

  // A cubic from the definition box to the term it defines. Rects are {x, y, w, h} in the stage's coordinates.
  function connectorPath(from, to, side) {
    var x1 = from.x + from.w / 2, x2 = to.x + to.w / 2, y1, y2;
    if (side === "above") { y1 = from.y + from.h; y2 = to.y; } else { y1 = from.y; y2 = to.y + to.h; }
    var dy = (y2 - y1) / 2;
    var r = function (v) { return Math.round(v * 10) / 10; };
    return "M " + r(x1) + " " + r(y1) + " C " + r(x1) + " " + r(y1 + dy) + " " + r(x2) + " " + r(y2 - dy) + " " + r(x2) + " " + r(y2);
  }

  // Left edges for a row of boxes, each centred on its term (centers, in reading order), kept inside [0, room] and at
  // least `gap` apart; a box pushed right past its term (less `inset`) moves the one before it left; null when they do not fit in one row. All in the stage's coordinates.
  function alignRow(widths, centers, room, gap, inset) {
    var total = widths.reduce(function (a, w) { return a + w; }, 0) + gap * (widths.length - 1);
    if (total > room) return null;
    var left = [], i;
    var totalFrom = function (k) { return widths.slice(k).reduce(function (a, w) { return a + w; }, 0) + gap * (widths.length - 1 - k); };
    for (i = 0; i < widths.length; i++)
      left[i] = Math.max(centers[i] - widths[i] / 2, i ? left[i - 1] + widths[i - 1] + gap : 0);
    for (i = widths.length - 1; i >= 0; i--)
      left[i] = Math.min(left[i], i && inset != null ? Math.max(centers[i] - inset, total - totalFrom(i)) : left[i], (i < widths.length - 1 ? left[i + 1] - gap : room) - widths[i]);
    return left;
  }

  // Which row of the "switch c" table lists a method (figure "one family"): -1 if none.
  function switchRowFor(method, rows) {
    for (var i = 0; i < rows.length; i++) {
      var text = rows[i], prev;
      do { prev = text; text = text.replace(/\([^()]*\)/g, ""); } while (text !== prev);   // drop (…) notes
      var names = text.split(/,|\band\b/).map(function (s) { return s.replace(/\s+/g, " ").trim(); });
      if (names.indexOf(method) !== -1) return i;
    }
    return -1;
  }

  if (typeof module === "object" && module.exports) {
    module.exports = { fitScale: fitScale, labelPad: labelPad, settleMs: settleMs, contentWidth: contentWidth, connectorPath: connectorPath, switchRowFor: switchRowFor, alignRow: alignRow };
    return;
  }

  // ── browser ────────────────────────────────────────────────────────────────────────────────────────
  var doc = root.document;
  var reduced = root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var SVGNS = "http://www.w3.org/2000/svg";

  function rectIn(el, stage) {
    var a = el.getBoundingClientRect(), b = stage.getBoundingClientRect();
    return { x: a.left - b.left, y: a.top - b.top, w: a.width, h: a.height };
  }

  function textOf(el) {
    var c = el.cloneNode(true);
    Array.prototype.forEach.call(c.querySelectorAll(".katex-mathml"), function (m) { m.remove(); });
    return c.textContent.replace(/\s+/g, " ").trim();
  }

  function Figure(fig) {
    this.fig = fig;
    this.stage = fig.querySelector(".eq-stage");
    this.parts = Array.prototype.slice.call(fig.querySelectorAll("[data-eq-part]"));
    this.defs = Array.prototype.slice.call(fig.querySelectorAll(".eq-def[data-eq-target]"));
    this.pinned = null;
    this.svg = null;
    this.paths = [];
  }

  Figure.prototype.mark = function (name) { return this.fig.querySelector('[data-eq-mark="' + name + '"]'); };

  // everything that lights up for a key: "part:N" or "mark:name"
  Figure.prototype.related = function (key) {
    var self = this, on = [];
    if (key.indexOf("part:") === 0) {
      var p = this.fig.querySelector('[data-eq-part="' + key.slice(5) + '"]');
      if (p) on.push(p);
    } else {
      var name = key.slice(5), m = this.mark(name);
      if (m) on.push(m);
      this.defs.forEach(function (d, i) {
        if (d.getAttribute("data-eq-target") === name) {
          on.push(d); if (self.paths[i]) on.push(self.paths[i]);
          if (m) m.setAttribute("data-eq-color", d.getAttribute("data-eq-color") || "defn");   // the term glows in its box's colour
        }
      });
    }
    return on;
  };

  Figure.prototype.focus = function (key) {
    var fig = this.fig;
    Array.prototype.forEach.call(fig.querySelectorAll(".is-on, .is-host"), function (el) {
      el.classList.remove("is-on"); el.classList.remove("is-host");
    });
    if (!key) { fig.classList.remove("eq-focus"); return; }
    var on = this.related(key);
    if (!on.length) { fig.classList.remove("eq-focus"); return; }
    fig.classList.add("eq-focus");
    on.forEach(function (el) { el.classList.add("is-on"); });
    // a part that contains the lit one stays bright (the braces nest, e.g. the importance ratio inside an average)
    this.parts.forEach(function (p) {
      if (!p.classList.contains("is-on") && on.some(function (el) { return p !== el && p.contains(el); })) p.classList.add("is-host");
    });
  };

  // "one family": each box sits over (or under) the term it explains, so its connector runs straight
  Figure.prototype.alignBoxes = function () {
    var self = this, stage = this.stage;
    if (!stage || !stage.classList.contains("eq-family")) return;
    this.defs.forEach(function (d) { d.style.left = ""; });
    if (root.innerWidth < 640) return;                     // phones: the boxes stack and the lines are hidden
    Array.prototype.forEach.call(stage.querySelectorAll(".eq-defs"), function (row) {
      var boxes = self.defs.filter(function (d) { return d.parentNode === row; });
      var marks = boxes.map(function (d) { return self.mark(d.getAttribute("data-eq-target")); });
      if (!boxes.length || marks.some(function (m) { return !m; })) return;
      var rects = boxes.map(function (d) { return rectIn(d, stage); }), pad = 12;
      var left = alignRow(rects.map(function (r) { return r.w; }),
        marks.map(function (m) { var r = rectIn(m, stage); return r.x + r.w / 2 - pad; }), stage.clientWidth - 2 * pad, 20, 24);
      if (left) boxes.forEach(function (d, i) { d.style.left = Math.round(left[i] + pad - rects[i].x) + "px"; });
    });
  };

  Figure.prototype.drawConnectors = function () {
    if (!this.defs.length || !this.stage) return;
    if (!this.svg) {
      this.svg = doc.createElementNS(SVGNS, "svg");
      this.svg.setAttribute("class", "eq-links");
      this.svg.setAttribute("aria-hidden", "true");
      this.stage.appendChild(this.svg);
    }
    var self = this, stage = this.stage;
    this.svg.setAttribute("width", stage.clientWidth);
    this.svg.setAttribute("height", stage.clientHeight);
    this.defs.forEach(function (d, i) {
      var target = self.mark(d.getAttribute("data-eq-target"));
      if (!target) return;
      var path = self.paths[i];
      if (!path) {
        path = self.paths[i] = doc.createElementNS(SVGNS, "path");
        path.setAttribute("data-eq-color", d.getAttribute("data-eq-color") || "defn");
        self.svg.appendChild(path);
      }
      var side = d.parentNode.classList.contains("above") ? "above" : "below";
      var from = rectIn(d, stage), to = rectIn(target, stage);
      if (stage.classList.contains("eq-family")) {            // leave the box right above / below the term
        var x = Math.min(Math.max(to.x + to.w / 2, from.x + 14), from.x + from.w - 14);
        from = { x: x, y: from.y, w: 0, h: from.h };
        var tall = d.getAttribute("data-eq-target") === "t2" ? 10 : 2;          // stop at the frame, not at the letters
        to = { x: to.x, y: to.y - tall, w: to.w, h: to.h + 2 * tall };
      }
      path.setAttribute("d", connectorPath(from, { x: to.x, y: to.y - 2, w: to.w, h: to.h + 4 }, side));
      if (path.getTotalLength) path.style.setProperty("--len", Math.ceil(path.getTotalLength()));
    });
  };

  // shrink a wide equation (or definition) to fit its column: font-size scale, so KaTeX's em layout holds
  Figure.prototype.fit = function () {
    var fig = this.fig, boxes = Array.prototype.slice.call(fig.querySelectorAll(".eq-main"))
      .concat(Array.prototype.slice.call(fig.querySelectorAll(".eq-def-math")));   // mains first: the boxes follow them
    boxes.forEach(function (box) {
      var k = box.querySelector(".katex-display > .katex, .katex");
      if (!k) return;
      box.style.setProperty("--eq-scale", 1);
      var hug = box.classList.contains("eq-main") && box.parentNode.classList.contains("eq-stage");
      var col = box.classList.contains("eq-main") && box.parentNode.classList.contains("eq-col");   // side by side
      if (hug || col) { box.style.paddingLeft = ""; box.style.paddingRight = ""; }
      // labels are zero-width (\mathclap) and hang out sideways: measure the whole ink
      var left = Infinity, right = -Infinity, bl = Infinity, br = -Infinity;
      Array.prototype.forEach.call(k.querySelectorAll(".katex-html > .base"), function (el) {
        var r = el.getBoundingClientRect();
        if (r.width) { bl = Math.min(bl, r.left); br = Math.max(br, r.right); }
      });
      // .katex is a full-width block in display mode: measure its .base runs (the ink), plus the labels
      Array.prototype.slice.call(k.querySelectorAll(".katex-html > .base"))
        .concat(Array.prototype.slice.call(box.querySelectorAll("[data-eq-label]"))).forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (r.width) { left = Math.min(left, r.left); right = Math.max(right, r.right); }
      });
      var floor = root.innerWidth < 640 ? 0.74 : 0.62;     // phones: keep it readable and let it scroll
      var bs = root.getComputedStyle(box);
      var avail = contentWidth(box.clientWidth, bs.paddingLeft, bs.paddingRight);
      if (hug) {             // the card hugs its equation: the room it may take is the figure's, less the card's sides
        var cs = root.getComputedStyle(box.parentNode);
        avail = box.parentNode.parentNode.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)
          - parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
      }
      var def = box.classList.contains("eq-def-math") ? box.closest(".eq-def") : null;
      if (def && def.parentNode) {   // a definition box is as wide as its content: fit it to the row it sits in, not to itself
        var ds = root.getComputedStyle(def), row = root.getComputedStyle(def.parentNode);
        avail = def.parentNode.clientWidth - parseFloat(row.paddingLeft) - parseFloat(row.paddingRight)
          - parseFloat(ds.paddingLeft) - parseFloat(ds.paddingRight) - parseFloat(ds.borderLeftWidth) - parseFloat(ds.borderRightWidth);
      }
      if (col) {                 // side by side: the figure's room, less the card's sides and the rule, shared out
        var stage = box.parentNode.parentNode, ss = root.getComputedStyle(stage), rule = root.getComputedStyle(stage, "::after");
        var n = stage.querySelectorAll(".eq-col").length;
        var inner = stage.parentNode.clientWidth - parseFloat(ss.paddingLeft) - parseFloat(ss.paddingRight)
          - parseFloat(ss.borderLeftWidth) - parseFloat(ss.borderRightWidth);
        var stacked = root.getComputedStyle(stage).gridTemplateColumns.split(" ").length < 3;
        avail = stacked ? inner : (inner - (parseFloat(rule.width) || 0) - parseFloat(rule.marginLeft || 0) - parseFloat(rule.marginRight || 0)) / n;
      }
      var s = fitScale(right - left + 8, avail, floor);
      box.style.setProperty("--eq-scale", s);
      if ((hug || col) && isFinite(bl)) {
        var pad = labelPad({ left: bl, right: br }, { left: left, right: right }, s);
        box.style.paddingLeft = pad.l + "px"; box.style.paddingRight = pad.r + "px";
      }
      box.classList.toggle("eq-scrolls", (right - left) * s > avail + 1);
      if (box.classList.contains("eq-main")) fig.style.setProperty("--eq-main-scale", s);  // definitions never outgrow it
    });
  };

  Figure.prototype.wire = function () {
    var self = this, fig = this.fig;
    this.parts.forEach(function (p) {
      var label = p.querySelector("[data-eq-label]");
      p.setAttribute("tabindex", "0");
      p.setAttribute("role", "button");
      if (label) p.setAttribute("aria-label", textOf(label));
      p.style.setProperty("--i", p.getAttribute("data-eq-part"));
    });
    this.defs.forEach(function (d, i) {
      d.setAttribute("tabindex", "0");
      d.style.setProperty("--i", i + 1);
    });
    var keyOf = function (el) {
      var part = el.closest && el.closest("[data-eq-part]");
      if (part && fig.contains(part)) {
        // innermost part under the pointer
        return "part:" + part.getAttribute("data-eq-part");
      }
      var def = el.closest && el.closest(".eq-def[data-eq-target]");
      if (def) return "mark:" + def.getAttribute("data-eq-target");
      var mark = el.closest && el.closest("[data-eq-mark]");
      if (mark && self.defs.some(function (d) { return d.getAttribute("data-eq-target") === mark.getAttribute("data-eq-mark"); }))
        return "mark:" + mark.getAttribute("data-eq-mark");
      return null;
    };
    fig.addEventListener("pointerover", function (e) { if (e.pointerType !== "touch" && !self.pinned) self.focus(keyOf(e.target)); });
    fig.addEventListener("pointerleave", function () { if (!self.pinned) self.focus(null); });
    fig.addEventListener("focusin", function (e) { self.focus(keyOf(e.target)); });
    fig.addEventListener("focusout", function () { if (!self.pinned) self.focus(null); });
    fig.addEventListener("click", function (e) {             // tap (and click) pins; tapping it again unpins
      var key = keyOf(e.target);
      self.pinned = key && key !== self.pinned ? key : null;
      self.focus(self.pinned);
    });
    fig.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { self.pinned = null; self.focus(null); return; }
      if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("[data-eq-part], .eq-def[data-eq-target]")) {
        e.preventDefault();                                   // like a click: pin it, again to unpin
        var key = keyOf(e.target);
        self.pinned = key && key !== self.pinned ? key : null;
        self.focus(self.pinned || key);
      }
    });
    doc.addEventListener("pointerup", function (e) {        // a tap anywhere else lets go (iOS fires no click on text)
      if (self.pinned && !fig.contains(e.target)) { self.pinned = null; self.focus(null); }
    });
    var main = fig.querySelector(".eq-main");
    if (main) {
      var hint = doc.createElement("p");                     // shown (CSS) only when the equation scrolls
      hint.className = "eq-scroll-hint";
      hint.setAttribute("aria-hidden", "true");
      hint.textContent = "\u2194 scroll the equation sideways";
      main.parentNode.insertBefore(hint, main.nextSibling);
      main.addEventListener("scroll", function () { self.drawConnectors(); }, { passive: true });
    }
    this.wireFamily();
  };

  // "one family": hovering a method in the table lights its correction factor and its row of the switch c
  Figure.prototype.wireFamily = function () {
    var fig = this.fig, weights = fig.querySelector(".eq-weights"), sw = fig.querySelector(".eq-switch");
    if (!weights || !sw) return;
    var rows = Array.prototype.slice.call(sw.querySelectorAll("tr"));
    var rowTexts = rows.map(function (r) { return textOf(r.querySelector("td")); });
    var clear = function () {
      Array.prototype.forEach.call(fig.querySelectorAll(".is-method"), function (el) { el.classList.remove("is-method"); });
    };
    Array.prototype.forEach.call(weights.querySelectorAll("th"), function (th) {
      var name = textOf(th);
      if (!name) return;
      var td = th.nextElementSibling;
      var on = function () {
        clear();
        th.classList.add("is-method"); if (td) td.classList.add("is-method");
        var i = switchRowFor(name, rowTexts);
        if (i >= 0) rows[i].classList.add("is-method");
      };
      th.setAttribute("tabindex", "0");
      th.addEventListener("pointerenter", on);
      th.addEventListener("focus", on);
      if (td) td.addEventListener("pointerenter", on);
    });
    weights.addEventListener("pointerleave", clear);
    weights.addEventListener("focusout", clear);
  };

  function init() {
    var figs = Array.prototype.slice.call(doc.querySelectorAll("figure.eq-live")).map(function (f) {
      var F = new Figure(f);
      F.wire();
      return F;
    });
    if (!figs.length) return;
    var layout = function (F) { F.fit(); F.alignBoxes(); F.drawConnectors(); };
    var fontsReady = doc.fonts && doc.fonts.ready ? doc.fonts.ready : Promise.resolve();
    fontsReady.then(function () { figs.forEach(layout); });
    if ("ResizeObserver" in root) {
      var ro = new ResizeObserver(function (entries) {
        entries.forEach(function (en) {
          var F = figs.filter(function (x) { return x.fig === en.target; })[0];
          if (F) layout(F);
        });
      });
      figs.forEach(function (F) { ro.observe(F.fig); });
    } else {
      root.addEventListener("resize", function () { figs.forEach(layout); });
    }
    // draw-in and the diagram's flow animation only while on screen
    doc.documentElement.classList.add("eq-js");
    if (reduced || !("IntersectionObserver" in root)) {
      figs.forEach(function (F) { F.fig.classList.add("eq-in"); });
      return;
    }
    doc.documentElement.classList.add("eq-anim");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        en.target.classList.toggle("eq-onscreen", en.isIntersecting);
        if (en.isIntersecting && !en.target.classList.contains("eq-in")) {
          var t = en.target;
          t.classList.add("eq-in");
          setTimeout(function () { t.classList.add("eq-settled"); },
            settleMs(t.querySelectorAll("[data-eq-label]").length, t.querySelectorAll(".eq-def").length) + 100);
        }
      });
    }, { rootMargin: "0px 0px -10% 0px", threshold: 0.2 });
    figs.forEach(function (F) { io.observe(F.fig); });
  }

  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", init); else init();
})(typeof window !== "undefined" ? window : this);
