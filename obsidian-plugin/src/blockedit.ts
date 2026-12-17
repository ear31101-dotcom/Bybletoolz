// Finding a `byble` block in a note's text and changing one of its lines.
// Kept free of Obsidian imports so it can be tested in Node.

const OPEN_FENCE = /^\s*(`{3,}|~{3,})\s*byble\s*$/;

export interface BlockSpan {
  start: number; // line of the opening fence
  end: number; // line of the closing fence
}

/**
 * Find the `byble` block whose content is `source`.
 * `hint` is the opening-fence line Obsidian reported, when it reported one;
 * a block there wins, otherwise the first block with the same content.
 */
export function findBlock(lines: string[], source: string, hint?: number): BlockSpan | null {
  const want = source.trim();
  const matches: BlockSpan[] = [];
  for (let i = 0; i < lines.length; i++) {
    const open = lines[i].match(OPEN_FENCE);
    if (!open) continue;
    const fence = open[1];
    let j = i + 1;
    while (j < lines.length && !lines[j].trim().startsWith(fence)) j++;
    if (j >= lines.length) break; // unclosed block
    if (lines.slice(i + 1, j).join("\n").trim() === want) matches.push({ start: i, end: j });
    i = j;
  }
  if (!matches.length) return null;
  return matches.find((m) => m.start === hint) ?? matches[0];
}

/**
 * The edit that sets content line `offset` of the block to `value`:
 * replace that line if the block has it, otherwise insert a new line
 * just before the closing fence.
 */
export function lineEdit(span: BlockSpan, offset: number, value: string): { line: number; insert: boolean } {
  const line = span.start + 1 + offset;
  return line < span.end ? { line, insert: false } : { line: span.end, insert: true };
}

/** Apply `lineEdit` to a whole note's text. Returns null if the block wasn't found. */
export function setBlockLine(
  text: string,
  source: string,
  offset: number,
  value: string,
  hint?: number,
): string | null {
  const lines = text.split("\n");
  const span = findBlock(lines, source, hint);
  if (!span) return null;
  const { line, insert } = lineEdit(span, offset, value);
  if (insert) lines.splice(line, 0, value);
  else lines[line] = value;
  return lines.join("\n");
}
