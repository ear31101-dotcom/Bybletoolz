import { readFileSync } from "fs";
import { BibleData } from "../src/data";
import { Meta, RefParser } from "../src/ref";

// Point BYBLE_DATA at an export folder (obsidian-plugin/export.py OUT_DIR).
export const DATA_DIR = process.env.BYBLE_DATA ?? "";

export async function load(): Promise<{ data: BibleData; meta: Meta; parser: RefParser }> {
  if (!DATA_DIR) throw new Error("Set BYBLE_DATA to an export folder");
  const data = new BibleData(async (p) => {
    const b = readFileSync(p);
    return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
  }, DATA_DIR);
  const meta = await data.loadMeta();
  return { data, meta, parser: new RefParser(meta) };
}
