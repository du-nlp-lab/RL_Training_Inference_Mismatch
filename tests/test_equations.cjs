// Tests for website/static/js/equations.js: the pure helpers behind the interactive equation figures.
// Run: node tests/test_equations.cjs
"use strict";
const assert = require("assert");
const path = require("path");
const { fitScale, connectorPath, switchRowFor, alignRow, labelPad, settleMs, contentWidth } = require(path.join(__dirname, "..", "website", "static", "js", "equations.js"));

const tests = {
  "contentWidth: the room inside a box is its width less its side padding"() {
    assert.strictEqual(contentWidth(400, "48px", "48px"), 304);
    assert.strictEqual(contentWidth(400, "0px", ""), 400);
  },
  "settleMs: the draw-in ends after the last label (parts only)"() {
    assert.strictEqual(settleMs(3, 0), 1010);
    assert.strictEqual(settleMs(10, 0), 1850);
  },
  "settleMs: with boxes, after the connectors are drawn"() {
    assert.strictEqual(settleMs(0, 2), 1400);
    assert.strictEqual(settleMs(1, 6), 1570);
  },
  "labelPad: room for labels that hang past the equation, scaled"() {
    assert.deepStrictEqual(labelPad({ left: 100, right: 400 }, { left: 70, right: 460 }, 1), { l: 34, r: 64 });
    assert.deepStrictEqual(labelPad({ left: 100, right: 400 }, { left: 70, right: 460 }, 0.5), { l: 19, r: 34 });
  },
  "labelPad: labels inside the equation need only the base gap"() {
    assert.deepStrictEqual(labelPad({ left: 100, right: 400 }, { left: 120, right: 380 }, 1), { l: 4, r: 4 });
  },
  "fitScale: 1 when the equation fits"() {
    assert.strictEqual(fitScale(500, 600), 1);
    assert.strictEqual(fitScale(600, 600), 1);
  },
  "fitScale: shrinks to the box width above the floor"() {
    assert.ok(Math.abs(fitScale(800, 600) - 0.75) < 1e-9);
  },
  "fitScale: never below the floor (then it scrolls)"() {
    assert.strictEqual(fitScale(2000, 600), 0.62);
    assert.strictEqual(fitScale(2000, 600, 0.5), 0.5);
  },
  "fitScale: no width yet means no scaling"() {
    assert.strictEqual(fitScale(0, 600), 1);
    assert.strictEqual(fitScale(500, 0), 1);
  },
  "connectorPath above: box bottom centre to term top centre"() {
    const d = connectorPath({ x: 100, y: 0, w: 200, h: 50 }, { x: 300, y: 120, w: 40, h: 30 }, "above");
    const nums = d.match(/-?[\d.]+/g).map(Number);
    assert.ok(d.startsWith("M"));
    assert.deepStrictEqual(nums.slice(0, 2), [200, 50]);       // start: bottom centre of the box
    assert.deepStrictEqual(nums.slice(-2), [320, 120]);        // end: top centre of the term
  },
  "connectorPath below: box top centre to term bottom centre"() {
    const d = connectorPath({ x: 0, y: 200, w: 100, h: 40 }, { x: 10, y: 100, w: 20, h: 30 }, "below");
    const nums = d.match(/-?[\d.]+/g).map(Number);
    assert.deepStrictEqual(nums.slice(0, 2), [50, 200]);
    assert.deepStrictEqual(nums.slice(-2), [20, 130]);
  },
  "connectorPath: a vertical-ish cubic"() {
    const d = connectorPath({ x: 0, y: 0, w: 100, h: 50 }, { x: 0, y: 100, w: 100, h: 20 }, "above");
    assert.ok(/ C /.test(d));
  },
  "alignRow: centred on the terms when there is room"() {
    assert.deepStrictEqual(alignRow([100, 100], [100, 400], 600, 20), [50, 350]);
  },
  "alignRow: boxes never overlap or leave the figure"() {
    assert.deepStrictEqual(alignRow([200, 300], [200, 300], 600, 20), [80, 300]);
    assert.deepStrictEqual(alignRow([200, 100], [50, 590], 600, 20), [0, 500]);
  },
  "alignRow: a box stays under its term by moving the one before it"() {
    assert.deepStrictEqual(alignRow([200, 300], [200, 300], 600, 20, 24), [56, 276]);
    assert.deepStrictEqual(alignRow([200, 300], [100, 150], 600, 20, 24), [0, 220]);     // no room on the left: as near as it can
  },
  "alignRow: null when one row is too narrow"() {
    assert.strictEqual(alignRow([300, 300], [100, 400], 600, 20), null);
  },
  "switchRowFor: which c-row lists a method"() {
    const rows = ["REINFORCE, IS, TIS, CISPO, IcePop", "score centering (w = 1) and SC + TIS (w = min(r, C))"];
    assert.strictEqual(switchRowFor("TIS", rows), 0);
    assert.strictEqual(switchRowFor("IcePop", rows), 0);
    assert.strictEqual(switchRowFor("REINFORCE", rows), 0);
    assert.strictEqual(switchRowFor("SC + TIS", rows), 1);
    assert.strictEqual(switchRowFor("nothing", rows), -1);
  },
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log("ok  ", name); } catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message); }
}
console.log(`${Object.keys(tests).length - failed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
