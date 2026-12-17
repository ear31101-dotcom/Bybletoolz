import { test } from "node:test";
import assert from "node:assert/strict";
import { findBlock, setBlockLine } from "../src/blockedit";

const note = [
  "# Notes",
  "```byble",
  "Jn 3:16",
  "```",
  "text",
  "```byble",
  "Eph 2:8-9",
  "1 Jn 1:9",
  "```",
  "```byble",
  "",
  "```",
  "```byble",
  "Jn 3:16",
  "```",
].join("\n");

test("finds a block by its content", () => {
  const lines = note.split("\n");
  assert.deepEqual(findBlock(lines, "Jn 3:16"), { start: 1, end: 3 });
  assert.deepEqual(findBlock(lines, "Eph 2:8-9\n1 Jn 1:9"), { start: 5, end: 8 });
  assert.deepEqual(findBlock(lines, ""), { start: 9, end: 11 });
  assert.equal(findBlock(lines, "Gen 1:1"), null);
});

test("the reported position picks between identical blocks", () => {
  const lines = note.split("\n");
  assert.deepEqual(findBlock(lines, "Jn 3:16", 12), { start: 12, end: 14 });
  assert.deepEqual(findBlock(lines, "Jn 3:16", 99), { start: 1, end: 3 });
});

test("replaces the right line", () => {
  const out = setBlockLine(note, "Jn 3:16", 0, "Jn 3", 1)!.split("\n");
  assert.equal(out[2], "Jn 3");
  assert.equal(out[13], "Jn 3:16"); // the other identical block is untouched
  const second = setBlockLine(note, "Eph 2:8-9\n1 Jn 1:9", 1, "1 Jn 1:7")!.split("\n");
  assert.deepEqual(second.slice(5, 9), ["```byble", "Eph 2:8-9", "1 Jn 1:7", "```"]);
});

test("fills an empty block", () => {
  const out = setBlockLine(note, "", 0, "Ps 23")!.split("\n");
  assert.deepEqual(out.slice(9, 12), ["```byble", "Ps 23", "```"]);
  const tight = setBlockLine("```byble\n```", "", 0, "Ps 23");
  assert.equal(tight, "```byble\nPs 23\n```");
});

test("returns null when the block is gone", () => {
  assert.equal(setBlockLine(note, "Rom 1:1", 0, "Rom 1:2"), null);
});
