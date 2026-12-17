// Loads the files written by obsidian-plugin/export.py. Reading goes through a
// caller-supplied function so the same code runs in Obsidian (desktop and
// mobile, via app.vault.adapter) and in Node tests.

import { gunzipSync } from "fflate";
import type { Meta } from "./ref";

export const DATA_VERSION = 1;

/** [position, strongs, original, transliteration, form, gloss, "H" | "G"] */
export type Word = [number, string, string, string, string, string, string];
/** [bookIndex, chapter, verse] */
export type XrefTarget = [number, number, number];
/** [quote, tag, note] */
export type Note = [string, string, string];

export interface VerseData {
  t: Record<string, string>;
  w: Word[];
  x: XrefTarget[];
  n: Note[];
}

interface BookFile {
  book: string;
  chapters: VerseData[][];
}

/** A full Strong's entry, as shown when a word is tapped. */
export interface LexEntry {
  number: string;
  language: "Greek" | "Hebrew";
  word: string;
  transliteration: string;
  pronunciation: string;
  gloss: string;
  root: string;
  definition: string; // senses on separate lines
}

/** [word, transliteration, pronunciation, gloss, root, definition] */
type LexRow = [string, string, string, string, string, string];

export type ReadBinary = (path: string) => Promise<ArrayBuffer>;

const decoder = new TextDecoder("utf-8");

export class BibleData {
  private meta: Meta | null = null;
  private kjv: Record<string, string[][]> | null = null;
  private books = new Map<string, BookFile>(); // insertion order = LRU order
  private lexicons = new Map<string, Promise<Record<string, LexRow>>>();
  private static MAX_BOOKS = 3;

  constructor(private read: ReadBinary, private base: string) {}

  private path(name: string): string {
    return `${this.base}/${name}`;
  }

  private async readGz<T>(name: string): Promise<T> {
    const buf = await this.read(this.path(name));
    return JSON.parse(decoder.decode(gunzipSync(new Uint8Array(buf)))) as T;
  }

  async loadMeta(): Promise<Meta> {
    if (this.meta) return this.meta;
    const buf = await this.read(this.path("meta.json"));
    const meta = JSON.parse(decoder.decode(new Uint8Array(buf))) as Meta;
    if (meta.version !== DATA_VERSION) {
      throw new Error(
        `Bybletoolz data is version ${meta.version}, but this plugin needs version ${DATA_VERSION}. Rerun obsidian-plugin/export.py.`,
      );
    }
    this.meta = meta;
    return meta;
  }

  private async book(name: string): Promise<BookFile> {
    const cached = this.books.get(name);
    if (cached) {
      this.books.delete(name);
      this.books.set(name, cached);
      return cached;
    }
    const file = await this.readGz<BookFile>(`books/${name}.json.gz`);
    this.books.set(name, file);
    while (this.books.size > BibleData.MAX_BOOKS) {
      const oldest = this.books.keys().next().value as string;
      this.books.delete(oldest);
    }
    return file;
  }

  async verse(book: string, chapter: number, verse: number): Promise<VerseData | undefined> {
    const file = await this.book(book);
    return file.chapters[chapter - 1]?.[verse - 1];
  }

  /** Verses start..end of one chapter, in one translation. */
  async passage(
    book: string,
    chapter: number,
    start: number,
    end: number,
    translation: string,
  ): Promise<[number, string][]> {
    const file = await this.book(book);
    const ch = file.chapters[chapter - 1] ?? [];
    const out: [number, string][] = [];
    for (let v = start; v <= end; v++) {
      const text = ch[v - 1]?.t[translation];
      if (text) out.push([v, text]);
    }
    return out;
  }

  /** KJV text of any verse, used for cross-reference previews. */
  async kjvText(bookIndex: number, chapter: number, verse: number): Promise<string> {
    if (!this.kjv) this.kjv = await this.readGz<Record<string, string[][]>>("kjv.json.gz");
    return this.kjv[String(bookIndex)]?.[chapter - 1]?.[verse - 1] ?? "";
  }

  /**
   * The full lexicon entry for a Strong's number (G25, H7462), or null if
   * there is none. Each language's file is read the first time it's needed.
   */
  async lexEntry(number: string): Promise<LexEntry | null> {
    const n = number.trim().toUpperCase();
    const hebrew = n.startsWith("H");
    if (!hebrew && !n.startsWith("G")) return null;
    const key = hebrew ? "hebrew" : "greek";
    let file = this.lexicons.get(key);
    if (!file) {
      file = this.readGz<Record<string, LexRow>>(`lexicon/${key}.json.gz`);
      this.lexicons.set(key, file);
      file.catch(() => this.lexicons.delete(key)); // let a later tap try again
    }
    let table: Record<string, LexRow>;
    try {
      table = await file;
    } catch {
      throw new Error(
        "Word definitions aren't in the Bybletoolz data yet. Rerun obsidian-plugin/export.py and copy the data folder again.",
      );
    }
    const row = table[n];
    if (!row) return null;
    const [word, transliteration, pronunciation, gloss, root, definition] = row;
    return {
      number: n,
      language: hebrew ? "Hebrew" : "Greek",
      word, transliteration, pronunciation, gloss, root, definition,
    };
  }
}
