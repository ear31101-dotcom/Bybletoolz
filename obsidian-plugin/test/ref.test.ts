import { test } from "node:test";
import assert from "node:assert/strict";
import { load } from "./helpers";

test("references pick the right mode", async () => {
  const { parser } = await load();
  const cases: [string, string, string, number][] = [
    ["Jn 3:16", "exeg", "John 3:16", 1],
    ["Jn 3:16-17", "passage", "John 3:16–17", 2],
    ["Jn 3", "passage", "John 3", 36],
    ["john 3:16", "exeg", "John 3:16", 1],
    ["1 Jn 1:9", "exeg", "1 John 1:9", 1],
    ["1Jn 1:9", "exeg", "1 John 1:9", 1],
    ["Rom 5:18-19", "passage", "Romans 5:18–19", 2],
    ["Rom 5:18–19", "passage", "Romans 5:18–19", 2],
    ["Rom 5:18-18", "exeg", "Romans 5:18", 1],
    ["Ps 23", "passage", "Psalms 23", 6],
    ["Song of Solomon 2:1", "exeg", "Song of Solomon 2:1", 1],
    ["Rev 22:21", "exeg", "Revelation 22:21", 1],
  ];
  for (const [input, mode, label, count] of cases) {
    const r = parser.parse(input);
    assert.ok(r.ok, `${input}: ${!r.ok && r.error}`);
    if (r.ok) {
      assert.equal(r.mode, mode, input);
      assert.equal(r.label, label, input);
      assert.equal(r.verseCount, count, input);
    }
  }
});

test("translation suffix", async () => {
  const { parser } = await load();
  const r = parser.parse("Ps 23 bsb");
  assert.ok(r.ok && r.ref.translation === "BSB");
  const bad = parser.parse("Ps 23 NIV");
  assert.ok(!bad.ok && /Unknown translation/.test(bad.error));
});

test("errors and suggestions", async () => {
  const { parser } = await load();
  const unknown = parser.parse("Rmo 1:1");
  assert.ok(!unknown.ok && /Unknown book/.test(unknown.error));
  const tooFar = parser.parse("Rom 5:99");
  assert.ok(!tooFar.ok && /has only 21 verses/.test(tooFar.error));
  const noChapter = parser.parse("Gen 51");
  assert.ok(!noChapter.ok && /50 chapters/.test(noChapter.error));
  const backwards = parser.parse("Rom 5:19-18");
  assert.ok(!backwards.ok);
  const partial = parser.parse("1 Jo");
  assert.ok(!partial.ok && partial.suggestions.includes("1 John"));
  assert.deepEqual(parser.suggestBooks("phil"), ["Philippians", "Philemon"]);
});
