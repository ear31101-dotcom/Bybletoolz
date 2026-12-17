// Builds the Markdown for Passage and Exeg. The same Markdown is inserted into
// notes and shown by `byble` code blocks, so a note reads the same either way.
// The layout follows modules/passage.py and modules/exeg.py.

import type { BibleData } from "./data";
import type { Meta, Ref } from "./ref";
import { refLabel } from "./ref";

/** Prefix every line with "> " so it sits inside a callout. */
function quote(text: string): string {
  return text
    .split("\n")
    .map((l) => (l.trim() ? `> ${l}` : ">"))
    .join("\n");
}

function cell(text: string): string {
  return text.replace(/\|/g, "\\|").replace(/\n/g, " ");
}

export async function passageMarkdown(
  data: BibleData,
  ref: Ref,
  translation: string,
  label: string,
): Promise<string> {
  const verses = await data.passage(ref.book, ref.chapter, ref.start, ref.end, translation);
  if (!verses.length) throw new Error(`No verses found for ${label} (${translation}).`);
  const body = verses.map(([v, text]) => `**${v}** ${text}`).join("\n\n");
  return `> [!quote] ${label} · ${translation}\n${quote(body)}\n`;
}

export async function exegMarkdown(data: BibleData, meta: Meta, ref: Ref): Promise<string> {
  const label = refLabel(ref.book, ref.chapter, ref.start);
  const v = await data.verse(ref.book, ref.chapter, ref.start);
  if (!v || !v.t.KJV) throw new Error(`Verse not found: ${label}.`);

  const parts: string[] = [];

  // 1. Passage: KJV, then other translations only where they differ
  const kjv = v.t.KJV;
  const lines = [`**KJV** ${kjv}`];
  for (const t of meta.translations) {
    if (t === "KJV") continue;
    const alt = v.t[t];
    if (alt && alt !== kjv) lines.push(`**${t}** ${alt}`);
  }
  parts.push(`> [!quote] ${label} · Exegetical Guide\n${quote(lines.join("\n\n"))}`);

  // 2. Original language
  if (v.w.length) {
    const hasForm = v.w.some((w) => w[4]);
    const head = hasForm
      ? "| # | Strong's | Original | Translit. | Form | Gloss |\n|---|---|---|---|---|---|"
      : "| # | Strong's | Original | Translit. | Gloss |\n|---|---|---|---|---|";
    const rows = v.w.map(([pos, num, orig, translit, form, gloss]) => {
      const c = [String(pos), num, orig, translit, ...(hasForm ? [form] : []), gloss];
      return `| ${c.map(cell).join(" | ")} |`;
    });
    parts.push(
      `> [!info]- Original Language (${v.w.length} words)\n${quote([head, ...rows].join("\n"))}`,
    );
  }

  // 3. Cross-references with KJV text
  if (v.x.length) {
    const items: string[] = [];
    for (const [b, c, vv] of v.x) {
      const name = meta.books[b]?.name ?? "?";
      const text = await data.kjvText(b, c, vv);
      items.push(`- **${refLabel(name, c, vv)}** ${text}`);
    }
    parts.push(`> [!example]- Cross-References (${v.x.length})\n${quote(items.join("\n"))}`);
  }

  // 4. Translation notes (unfoldingWord, CC BY-SA 4.0)
  if (v.n.length) {
    const notes = v.n.map(([q, tag, note]) => {
      const header = [q ? `**${q}**` : "", tag ? `*(${tag})*` : ""].filter(Boolean).join(" ");
      return header ? `${header}\n${note}` : note;
    });
    parts.push(
      `> [!note]- Translation Notes (${v.n.length})\n${quote(notes.join("\n\n"))}\n>\n> *Notes: unfoldingWord, CC BY-SA 4.0*`,
    );
  } else {
    parts.push(`> [!note]- Translation Notes\n> No translation notes for this verse.`);
  }

  return parts.join("\n\n") + "\n";
}

/** Markdown for a parsed reference, using the single-verse → Exeg rule. */
export async function studyMarkdown(
  data: BibleData,
  meta: Meta,
  ref: Ref,
  mode: "exeg" | "passage",
  label: string,
  defaultTranslation: string,
): Promise<string> {
  return mode === "exeg"
    ? exegMarkdown(data, meta, ref)
    : passageMarkdown(data, ref, ref.translation ?? defaultTranslation, label);
}
