import { test } from "node:test";
import assert from "node:assert/strict";
import { load } from "./helpers";
import { strongsSegments } from "../src/lexicon";

test("finds Strong's numbers in a root", () => {
  assert.deepEqual(strongsSegments("from G3004 (λέγω);"), [
    { text: "from " },
    { text: "G3004", number: "G3004" },
    { text: " (λέγω);" },
  ]);
  assert.deepEqual(strongsSegments("H0430, compare G25"), [
    { text: "H0430", number: "H430" },
    { text: ", compare " },
    { text: "G25", number: "G25" },
  ]);
  assert.deepEqual(strongsSegments("a primitive root;"), [{ text: "a primitive root;" }]);
  assert.deepEqual(strongsSegments("GH12 and G12345"), [{ text: "GH12 and G12345" }]);
});

test("greek lexicon entry", async () => {
  const { data } = await load();
  const e = await data.lexEntry("G25");
  assert.ok(e);
  assert.equal(e.language, "Greek");
  assert.equal(e.transliteration, "agapáō");
  assert.equal(e.pronunciation, "ag-ap-ah'-o");
  assert.equal(e.gloss, "to love");
  assert.match(e.definition, /to love, to feel and exhibit esteem/);
  assert.ok(e.definition.includes("\n"));
});

test("hebrew lexicon entry, any case", async () => {
  const { data } = await load();
  const e = await data.lexEntry("h7462");
  assert.ok(e);
  assert.equal(e.number, "H7462");
  assert.equal(e.language, "Hebrew");
  assert.equal(e.word, "רָעָה");
  assert.match(e.root, /primitive root/);
});

test("unknown numbers give null", async () => {
  const { data } = await load();
  assert.equal(await data.lexEntry("G99999"), null);
  assert.equal(await data.lexEntry("X1"), null);
});
