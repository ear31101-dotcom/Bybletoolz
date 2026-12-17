// Small text helpers for the word-definition panel. No Obsidian imports, so
// they can be tested in Node.

/** A piece of text, with the Strong's number it names if it is one. */
export interface Segment {
  text: string;
  number?: string;
}

const STRONGS = /\b([GH])0*(\d{1,4})\b/g;

/**
 * Split text such as "from G3004 (λέγω); compare H0430" into plain pieces
 * and Strong's numbers, so the numbers can be made tappable.
 * Leading zeros are dropped to match the lexicon's keys (H0430 → H430).
 */
export function strongsSegments(text: string): Segment[] {
  const out: Segment[] = [];
  let last = 0;
  for (const m of text.matchAll(STRONGS)) {
    const at = m.index ?? 0;
    if (at > last) out.push({ text: text.slice(last, at) });
    out.push({ text: m[0], number: `${m[1]}${m[2]}` });
    last = at + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}
