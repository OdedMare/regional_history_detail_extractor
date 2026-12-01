import assert from "node:assert/strict";
import { test } from "node:test";
import { parsePasted } from "../src/lib/whatsapp.ts";

test("android line gives insert time, sender and content", () => {
  const r = parsePasted("23.1.2025, 15:03 - ‏‪+972 52-924-1827‬‏: *יהודה-* ז.א סמוך לחלחול <ההודעה נערכה>");
  assert.equal(r.insertTime, "2025-01-23T15:03");
  assert.equal(r.sender, "+972 52-924-1827");
  assert.equal(r.content, "*יהודה-* ז.א סמוך לחלחול");
  assert.equal(r.messages, 1);
});

test("ios line with seconds and a two-digit year", () => {
  const r = parsePasted("[3/2/25, 9:05:12] חמ\"ל: נ.צ 714103/594828");
  assert.equal(r.insertTime, "2025-02-03T09:05");
  assert.equal(r.content, "נ.צ 714103/594828");
});

test("a continuation line stays in the content", () => {
  const r = parsePasted("23.1.2025, 15:03 - גאיה: *מנשה*\nנ.צ 714103/594828\n714129/594675");
  assert.equal(r.content, "*מנשה*\nנ.צ 714103/594828\n714129/594675");
});

test("plain text is left alone", () => {
  const r = parsePasted("ז.א בשעה 20:30");
  assert.deepEqual(r, { content: "ז.א בשעה 20:30", insertTime: null, sender: null, messages: 0 });
});

test("several pasted messages are counted", () => {
  const r = parsePasted("23.1.2025, 15:03 - a: x\n23.1.2025, 15:04 - a: y");
  assert.equal(r.messages, 2);
});

test("ios line starting with a direction mark, english edited tag", () => {
  const r = parsePasted("‎[06/10/2023, 15:50:27] ~ name: הדיווח לא נכון ‎<This message was edited>");
  assert.equal(r.insertTime, "2023-10-06T15:50");
  assert.equal(r.content, "הדיווח לא נכון");
});
