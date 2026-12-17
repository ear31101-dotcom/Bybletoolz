// Reference parsing for the plugin. Mirrors the verse-reference part of
// modules/parser.py, using the book aliases exported into meta.json.
//
// Mode rule: exactly one verse → Exeg; more than one (range or chapter) → Passage.

export interface BookMeta {
  name: string;
  aliases: string[];
  verses: number[]; // verse count per chapter
}

export interface Meta {
  version: number;
  generated: string;
  translations: string[];
  books: BookMeta[];
}

export type Mode = "exeg" | "passage";

export interface Ref {
  bookIndex: number;
  book: string;
  chapter: number;
  start: number;
  end: number;
  translation: string | null; // null → use the default
}

export type ParseResult =
  | { ok: true; ref: Ref; mode: Mode; verseCount: number; label: string }
  | { ok: false; error: string; suggestions: string[] };

const norm = (s: string) => s.toLowerCase().replace(/[\s.]/g, "");

export function refLabel(book: string, chapter: number, start?: number, end?: number): string {
  if (start === undefined) return `${book} ${chapter}`;
  if (end === undefined || end === start) return `${book} ${chapter}:${start}`;
  return `${book} ${chapter}:${start}–${end}`;
}

export class RefParser {
  private lookup = new Map<string, number>();

  constructor(private meta: Meta) {
    meta.books.forEach((b, i) => {
      this.lookup.set(norm(b.name), i);
      for (const a of b.aliases) this.lookup.set(norm(a), i);
    });
  }

  get books(): BookMeta[] {
    return this.meta.books;
  }

  /** Book names that start with what the user typed, for suggestions. */
  suggestBooks(typed: string, limit = 5): string[] {
    const t = norm(typed);
    if (!t) return [];
    const hits: string[] = [];
    this.meta.books.forEach((b) => {
      const keys = [b.name, ...b.aliases].map(norm);
      if (keys.some((k) => k.startsWith(t))) hits.push(b.name);
    });
    return hits.slice(0, limit);
  }

  private findBook(text: string): number | undefined {
    return this.lookup.get(norm(text));
  }

  parse(input: string): ParseResult {
    const fail = (error: string, suggestions: string[] = []): ParseResult => ({
      ok: false,
      error,
      suggestions,
    });

    let text = input.trim().replace(/[–—]/g, "-").replace(/\s+/g, " ");
    if (!text) return fail("Type a reference, for example Jn 3:16 or Rom 5:18-19.");

    // Optional trailing translation, e.g. "Jn 3:16 BSB"
    let translation: string | null = null;
    const tm = text.match(/^(.*\d)\s+([A-Za-z]{3})$/);
    if (tm) {
      const t = tm[2].toUpperCase();
      if (!this.meta.translations.includes(t)) {
        return fail(`Unknown translation "${tm[2]}". Available: ${this.meta.translations.join(", ")}.`);
      }
      translation = t;
      text = tm[1];
    }

    const m = text.match(/^(.+?)\s*(\d+)(?:\s*:\s*(\d+)(?:\s*-\s*(\d+))?)?$/);
    if (!m) {
      const sugg = this.suggestBooks(text);
      if (this.findBook(text) !== undefined || sugg.length) {
        return fail("Add a chapter and verse, for example Jn 3:16.", sugg);
      }
      return fail(`Unknown book "${text}". Try an abbreviation like Gen, Exo, Matt.`);
    }

    const [, bookText, chText, vStartText, vEndText] = m;
    const bookIndex = this.findBook(bookText);
    if (bookIndex === undefined) {
      return fail(
        `Unknown book "${bookText}". Try an abbreviation like Gen, Exo, Matt.`,
        this.suggestBooks(bookText),
      );
    }

    const book = this.meta.books[bookIndex];
    const chapter = parseInt(chText, 10);
    const chapters = book.verses.length;
    if (chapter < 1 || chapter > chapters) {
      return fail(`${book.name} has ${chapters} chapter${chapters === 1 ? "" : "s"}.`);
    }

    const maxVerse = book.verses[chapter - 1];
    let start: number;
    let end: number;
    let label: string;
    if (vStartText === undefined) {
      start = 1;
      end = maxVerse;
      label = refLabel(book.name, chapter);
    } else {
      start = parseInt(vStartText, 10);
      end = vEndText === undefined ? start : parseInt(vEndText, 10);
      if (start < 1 || start > maxVerse) {
        return fail(`${book.name} ${chapter} has only ${maxVerse} verses.`);
      }
      if (end < start) return fail("The end of the range comes before the start.");
      if (end > maxVerse) return fail(`${book.name} ${chapter} has only ${maxVerse} verses.`);
      label = refLabel(book.name, chapter, start, end);
    }

    const verseCount = end - start + 1;
    return {
      ok: true,
      ref: { bookIndex, book: book.name, chapter, start, end, translation },
      mode: verseCount === 1 ? "exeg" : "passage",
      verseCount,
      label,
    };
  }
}
