import assert from "node:assert/strict";
import { test } from "node:test";
import { highlight } from "../src/lib/highlight.ts";
import { formatLocal, stepTone } from "../src/lib/labels.ts";

test("marks time and coordinates, leaves the rest plain", () => {
  const pieces = highlight("ז.א בשעה 20:30 נ.צ 714103/594828.", [
    { text: "בשעה 20:30", kind: "time" },
    { text: "714103/594828", kind: "coordinate" },
    { text: null, kind: "place" },
  ]);
  assert.deepEqual(pieces.map((p) => [p.text, p.kind]), [
    ["ז.א ", null], ["בשעה 20:30", "time"], [" נ.צ ", null],
    ["714103/594828", "coordinate"], [".", null],
  ]);
});

test("overlapping marks keep the first", () => {
  const pieces = highlight("סמוך ליצהר", [
    { text: "סמוך ליצהר", kind: "place" }, { text: "יצהר", kind: "time" },
  ]);
  assert.deepEqual(pieces, [{ text: "סמוך ליצהר", kind: "place" }]);
});

test("local format reads the wall clock with the weekday", () => {
  assert.deepEqual(formatLocal("2025-01-23T20:30"), { date: "יום חמישי, 23.01.2025", time: "20:30" });
  assert.equal(formatLocal(null), null);
});

test("step tone from its first sign", () => {
  assert.equal(stepTone("✓ ok"), "good");
  assert.equal(stepTone("✗ no"), "bad");
  assert.equal(stepTone("← done"), "result");
  assert.equal(stepTone("המודל"), null);
});
