import { test } from "node:test";
import assert from "node:assert/strict";
import { load } from "./helpers";
import { exegMarkdown, passageMarkdown } from "../src/render";

test("passage markdown", async () => {
  const { data, parser } = await load();
  const r = parser.parse("Rom 5:18-19");
  assert.ok(r.ok);
  if (!r.ok) return;
  const md = await passageMarkdown(data, r.ref, "BSB", r.label);
  assert.match(md, /^> \[!quote\] Romans 5:18–19 · BSB\n/);
  assert.match(md, /> \*\*18\*\* /);
  assert.match(md, /> \*\*19\*\* /);
});

test("exeg markdown has all four sections", async () => {
  const { data, meta, parser } = await load();
  const r = parser.parse("Jn 3:16");
  assert.ok(r.ok);
  if (!r.ok) return;
  const md = await exegMarkdown(data, meta, r.ref);
  assert.match(md, /^> \[!quote\] John 3:16 · Exegetical Guide/);
  assert.match(md, /> \*\*KJV\*\* For God so loved the world/);
  assert.match(md, /> \[!info\]- Original Language \(\d+ words\)/);
  assert.match(md, /\| G25 \| ἀγαπάω \|/);
  assert.match(md, /> \[!example\]- Cross-References \(27\)/);
  assert.match(md, /> - \*\*1 John 4:9\*\* In this was manifested/);
  assert.match(md, /> \[!note\]- Translation Notes \(\d+\)/);
  // every line of the output belongs to a callout
  for (const line of md.trim().split("\n")) assert.ok(line === "" || line.startsWith(">"), line);
});

test("hebrew verse", async () => {
  const { data, meta, parser } = await load();
  const r = parser.parse("Gen 1:1");
  assert.ok(r.ok);
  if (!r.ok) return;
  const md = await exegMarkdown(data, meta, r.ref);
  assert.match(md, /H7225/);
});
