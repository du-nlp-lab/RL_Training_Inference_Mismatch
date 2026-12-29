/* Training–inference mismatch · small progressive enhancements. The page works without JavaScript. */
(function () {
  "use strict";
  var root = document.documentElement;
  var body = document.body;

  function store(key, value) {
    try { if (value === undefined) return localStorage.getItem(key); localStorage.setItem(key, value); }
    catch (e) { return null; }   // storage can be unavailable (private mode, sandboxed frames)
  }

  /* ── theme ── */
  var themeBtn = document.getElementById("toggle-theme");
  function syncTheme() {
    if (themeBtn) themeBtn.setAttribute("aria-pressed", String(root.getAttribute("data-theme") === "dark"));
  }
  syncTheme();
  if (themeBtn) themeBtn.addEventListener("click", function () {
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    store("tim-theme", next);
    syncTheme();
  });

  /* ── show / hide code ── */
  var codeBtn = document.getElementById("toggle-code");
  function setCode(show) {             // the class lives on <html> so the head script can set it before paint
    root.classList.toggle("hide-code", !show);
    if (codeBtn) codeBtn.setAttribute("aria-pressed", String(show));
  }
  setCode(!root.classList.contains("hide-code"));
  if (codeBtn) codeBtn.addEventListener("click", function () {
    var show = root.classList.contains("hide-code");
    // keep the reader's place: remember the first visible heading and scroll back to it
    var anchor = firstVisible();
    setCode(show);
    store("tim-code", show ? "1" : "0");
    if (anchor) anchor.scrollIntoView({ block: "start" });
  });

  /* ── copy buttons ── */
  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest && ev.target.closest(".copy-btn");
    if (!btn) return;
    var code = btn.parentElement.querySelector("code");
    var text = code ? code.innerText : "";
    function done(ok) {
      btn.textContent = ok ? "Copied" : "Press Ctrl+C";
      btn.classList.toggle("done", ok);
      setTimeout(function () { btn.textContent = "Copy"; btn.classList.remove("done"); }, 1600);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    } else {
      var ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      var ok = false; try { ok = document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta); done(ok);
    }
  });

  /* ── table of contents: scroll-spy ── */
  var links = Array.prototype.slice.call(document.querySelectorAll(".toc a[data-target]"));
  var targets = links.map(function (a) { return document.getElementById(a.getAttribute("data-target")); })
                     .filter(Boolean);
  var headings = Array.prototype.slice.call(document.querySelectorAll(".notebook h1[id], .notebook h2[id], .notebook h3[id]"));
  function firstVisible() {
    for (var i = 0; i < headings.length; i++) {
      if (headings[i].getBoundingClientRect().top > 0) return headings[i];
    }
    return null;
  }
  var active = null;
  var jumpTarget = null;                  // the section a clicked link points to, until the jump settles
  function updateSpy() {
    var y = window.innerHeight * 0.35, current = null;
    for (var i = 0; i < targets.length; i++) {
      if (targets[i].getBoundingClientRect().top - y <= 0) current = targets[i]; else break;
    }
    // at the very bottom the last section (Citation) can never reach the line above: it is the current one
    var last = targets[targets.length - 1];
    var atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
    if (atBottom && last && last.getBoundingClientRect().top < window.innerHeight) current = last;
    if (jumpTarget) current = jumpTarget;
    var id = current ? current.id : null;
    if (id === active) return;
    active = id;
    links.forEach(function (a) {
      var on = a.getAttribute("data-target") === id;
      a.classList.toggle("active", on);
      if (on) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
    });
    // unfold only the part that contains the current section
    var parts = document.querySelectorAll(".toc-part");
    var activeLink = document.querySelector(".toc a.active");
    var activePart = activeLink ? activeLink.closest(".toc-part") : parts[0];
    for (var k = 0; k < parts.length; k++) parts[k].classList.toggle("open", parts[k] === activePart);
    moveMarker();
    showSection(activeLink);
    var link = document.querySelector(".toc a.active");
    var box = document.querySelector(".sidebar-inner");
    if (link && box && !body.classList.contains("toc-visible")) {
      var r = link.getBoundingClientRect(), b = box.getBoundingClientRect();
      if (r.top < b.top + 40 || r.bottom > b.bottom - 40) box.scrollTop += r.top - b.top - b.height / 3;
    }
  }

  /* ── sidebar: a marker that slides to the current section ── */
  var marker = document.querySelector(".toc-marker");
  var tocNav = document.querySelector(".toc");
  function moveMarker() {
    if (!marker || !tocNav) return;
    var a = tocNav.querySelector("a.active");
    if (!a || !a.offsetParent) { marker.classList.remove("on"); return; }
    var nav = tocNav.getBoundingClientRect(), r = a.getBoundingClientRect();
    marker.style.transform = "translateY(" + (r.top - nav.top) + "px)";
    marker.style.height = r.height + "px";
    marker.classList.add("on");
  }
  // the part list unfolds with a short animation: follow it
  if (tocNav) tocNav.addEventListener("animationend", moveMarker);
  window.addEventListener("resize", moveMarker);

  /* ── top bar: the part and section being read ── */
  var sectionLabel = document.querySelector(".topbar-section");
  function plain(a) {                     // the link's text without its MathML copy
    var c = a.cloneNode(true);
    c.querySelectorAll(".katex-mathml").forEach(function (m) { m.remove(); });
    return c;
  }
  function showSection(activeLink) {
    if (!sectionLabel) return;
    var part = activeLink && activeLink.closest(".toc-part");
    if (!activeLink || !part || window.scrollY < 400) { sectionLabel.classList.remove("on"); return; }
    var partLink = part.querySelector(":scope > a");
    var partNum = partLink.querySelector(".h-num");
    var html = '<span class="ts-part">' + (partNum ? partNum.textContent : plain(partLink).textContent) + "</span>";
    if (activeLink !== partLink) {
      var t = plain(activeLink).querySelector(".h-text") || plain(activeLink);
      html += '<span class="ts-sep">/</span><span class="ts-sec">' + t.innerHTML + "</span>";
    } else if (partNum) {
      var pt = plain(partLink).querySelector(".h-text");
      if (pt) html += '<span class="ts-sep">/</span><span class="ts-sec">' + pt.innerHTML + "</span>";
    }
    sectionLabel.innerHTML = html;
    sectionLabel.classList.add("on");
  }

  /* ── cells fade in as they scroll into view (not with reduced motion) ── */
  if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    var cells = document.querySelectorAll(".notebook > .cell");
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in"); seen.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.02 });
    // cells already on screen (or above it, after a jump to an anchor) are shown at once
    cells.forEach(function (c) { if (c.getBoundingClientRect().top < window.innerHeight) c.classList.add("in"); else seen.observe(c); });
    body.classList.add("reveal");
  }

  /* ── reading progress + back to top ── */
  var bar = document.querySelector(".progress span");
  var toTop = document.querySelector(".to-top");
  var topbar = document.querySelector(".topbar");
  var ticking = false;
  function onScroll() {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(function () {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      if (bar) bar.style.width = (h > 0 ? (window.scrollY / h) * 100 : 0) + "%";
      if (toTop) toTop.hidden = window.scrollY < 1200;
      if (topbar) topbar.classList.toggle("scrolled", window.scrollY > 8);
      updateSpy();
      ticking = false;
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });

  /* ── in-page links: charts drawn during a smooth scroll change the page height, so the jump
     can stop short of its target. When scrolling settles, line the target up again; until then
     the sidebar shows the clicked section. ── */
  var settleTimer = null, settleTries = 0, settleChecks = 0, settleEl = null;
  function wanted(el) {                   // where the target should sit: below the top bar
    var pad = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
    var margin = parseFloat(getComputedStyle(el).scrollMarginTop) || 0;
    return Math.max(pad, margin);
  }
  function settle(delay) {
    clearTimeout(settleTimer);
    settleTimer = setTimeout(function () {
      if (!settleEl) return;
      var off = settleEl.getBoundingClientRect().top - wanted(settleEl);
      var maxY = document.documentElement.scrollHeight - window.innerHeight;
      var room = off > 0 ? maxY - window.scrollY : window.scrollY;
      if (Math.abs(off) > 4 && room > 4 && settleTries < 10) {
        settleTries++;
        settleChecks = 0;
        window.scrollTo({ top: window.scrollY + off, behavior: "instant" });
        settle();
        return;
      }
      // content above can still change size without a scroll event: look again a few times
      if (settleChecks < 3) { settleChecks++; settle(400); return; }
      settleEl = null; jumpTarget = null; updateSpy();
    }, delay || 200);
  }
  window.addEventListener("scroll", function () { if (settleEl) settle(); }, { passive: true });
  function stopSettle() {
    if (settleEl) { clearTimeout(settleTimer); settleEl = null; jumpTarget = null; updateSpy(); }
  }
  // the reader takes over (wheel, touch, keys, a press on the scrollbar or a button): stop lining up.
  // The click on the link itself comes after its own press, so it is not cancelled.
  ["wheel", "touchstart", "keydown", "pointerdown", "mousedown"].forEach(function (ev) {
    window.addEventListener(ev, stopSettle, { passive: true });
  });
  // back/forward to another place in the page
  window.addEventListener("hashchange", function () {
    if (settleEl && decodeURIComponent(location.hash.slice(1)) !== settleEl.id) stopSettle();
  });
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var el = document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
    if (!el) return;
    settleEl = el; settleTries = 0; settleChecks = 0;
    jumpTarget = targets.indexOf(el) >= 0 ? el : null;
    updateSpy();
    settle();
  });
  window.addEventListener("resize", onScroll);
  onScroll();
  if (toTop) toTop.addEventListener("click", function () { stopSettle(); window.scrollTo({ top: 0 }); });

  /* ── mobile table of contents ── */
  var openBtn = document.querySelector(".toc-open");
  var scrim = document.querySelector(".scrim");
  var sidebar = document.getElementById("sidebar");
  var narrow = window.matchMedia("(max-width: 1080px)");
  function setToc(open, returnFocus) {
    var wasOpen = body.classList.contains("toc-visible");
    body.classList.toggle("toc-visible", open);
    if (openBtn) openBtn.setAttribute("aria-expanded", String(open));
    if (scrim) scrim.hidden = !open;
    // a closed drawer must not be reachable with Tab or by screen readers
    if (sidebar) sidebar.inert = narrow.matches && !open;
    if (open && sidebar) {
      var target = sidebar.querySelector(".toc a.active") || sidebar.querySelector(".toc a");
      if (target) target.focus();
    } else if (wasOpen && returnFocus && openBtn) {
      openBtn.focus();
    }
  }
  setToc(false);
  if (narrow.addEventListener) narrow.addEventListener("change", function () { setToc(false); });
  if (openBtn) openBtn.addEventListener("click", function () { setToc(!body.classList.contains("toc-visible"), true); });
  if (scrim) scrim.addEventListener("click", function () { setToc(false, true); });
  links.forEach(function (a) { a.addEventListener("click", function () { if (narrow.matches) setToc(false); }); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && body.classList.contains("toc-visible")) setToc(false, true);
  });

  /* ── figure lightbox ── */
  var dialog = document.querySelector("dialog.lightbox");
  if (dialog && typeof dialog.showModal === "function") {
    var big = dialog.querySelector("img"), cap = dialog.querySelector(".lightbox-caption");
    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest && (ev.target.closest(".eq-figure .zoom") || ev.target.closest(".output-image img"));
      if (!btn) return;
      var img = btn.tagName === "IMG" ? btn : btn.querySelector("img");                 // plots: the image itself
      var fc = btn.tagName === "IMG" ? null : btn.parentElement.querySelector("figcaption");
      big.src = img.currentSrc || img.src;
      big.alt = img.alt;
      // on small screens show the figure at its natural size (scrollable) instead of squeezing it again
      var w = parseFloat(img.getAttribute("width"));
      big.style.width = window.innerWidth < 640 && w ? Math.round(w * 1.1) + "px" : "";
      var bigFrame = dialog.querySelector(".lightbox-frame");
      cap.innerHTML = fc ? fc.innerHTML : "";
      dialog.showModal();
      requestAnimationFrame(function () {                   // centre a wide figure in the zoom view too
        bigFrame.scrollLeft = (bigFrame.scrollWidth - bigFrame.clientWidth) / 2;
      });
    });
    dialog.addEventListener("click", function (ev) { if (ev.target === dialog) dialog.close(); });
  } else {
    // no <dialog> support: open the figure on its own
    document.addEventListener("click", function (ev) {
      var btn = ev.target.closest && (ev.target.closest(".eq-figure .zoom") || ev.target.closest(".output-image img"));
      if (btn) window.open((btn.tagName === "IMG" ? btn : btn.querySelector("img")).src, "_blank", "noopener");
    });
  }

  /* ── wide figures on small screens: say that they scroll sideways ── */
  function hintFigures() {
    document.querySelectorAll(".eq-figure").forEach(function (fig) {
      var frame = fig.querySelector(".zoom-frame"), hint = fig.querySelector(".zoom-hint");
      if (!frame || !hint) return;
      var wide = frame.scrollWidth > frame.clientWidth + 2;
      hint.textContent = wide ? "Swipe sideways · tap to enlarge" : "Tap to enlarge";
      if (wide && !frame.classList.contains("is-wide")) {   // start centred, not at the far left
        frame.scrollLeft = (frame.scrollWidth - frame.clientWidth) / 2;
      }
      frame.classList.toggle("is-wide", wide);
    });
  }
  window.addEventListener("load", hintFigures);
  window.addEventListener("resize", hintFigures);

  /* ── print: open every fold so nothing is missing on paper ── */
  var reopened = [];
  window.addEventListener("beforeprint", function () {
    document.querySelectorAll("details:not([open])").forEach(function (d) { d.open = true; reopened.push(d); });
  });
  window.addEventListener("afterprint", function () {
    reopened.forEach(function (d) { d.open = false; }); reopened = [];
  });

  /* ── open folded code when a link points inside it ── */
  var MERGED = {                                   // Part 1 sections that were merged (2026-12-28): old name -> new name
    "setup": "the-dataset-the-task-and-the-tools",
    "the-task-from-countdown-to-mini-countdown": "the-task-mini-countdown",
    "the-verifier-and-the-rl-view": "the-verifier-how-an-answer-is-scored"
  };
  function bareId(id) { return id.replace(/^(sec(-\d+)+|part-[0-9ivx]+)-/, ""); }
  function revealHash() {
    var id = location.hash && decodeURIComponent(location.hash.slice(1)), el = id && document.getElementById(id);
    if (id && !el && bareId(id) !== id) {        // a link from before the sections were renumbered: same name, new number
      var name = MERGED[bareId(id)] || bareId(id);
      el = Array.prototype.filter.call(document.querySelectorAll("[id^='sec-'], [id^='part-']"),
                                       function (e) { return bareId(e.id) === name; })[0];
      if (el) { history.replaceState(null, "", "#" + el.id); el.scrollIntoView(); }
    }
    var d = el && el.closest && el.closest("details");
    if (d) d.open = true;
  }
  window.addEventListener("hashchange", revealHash);
  revealHash();
})();
