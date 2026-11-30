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

test("grid labels cover every zone", async () => {
  const { gridLabel, AREA } = await import("../src/lib/labels.ts");
  assert.equal(gridLabel("UTM36N"), "UTM 36N");
  assert.equal(gridLabel("UTM37N"), "UTM 37N");
  assert.equal(gridLabel("UTM36N_SHORT"), "UTM 36N מקוצר");
  assert.equal(gridLabel("ITM"), "רשת ישראל (ITM)");
  assert.equal(gridLabel("SOMETHING"), "SOMETHING");
  assert.equal(AREA.extended, "מדינה שכנה");
});

test("every escalation code and mode has Hebrew", async () => {
  const { REASON, MODE } = await import("../src/lib/labels.ts");
  for (const code of ["relative_time", "several_clocks", "coordinate_hint", "ambiguous_coordinate", "forced"]) {
    assert.ok(REASON[code], code);
  }
  for (const mode of ["auto", "rules", "model"]) assert.ok(MODE[mode].label, mode);
});
