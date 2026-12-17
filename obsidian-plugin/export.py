#!/usr/bin/env python3
"""
Export bible.db into the data files the Bybletoolz Obsidian plugin reads.

The CLI is not touched: this script only reads bible.db and borrows two
helpers (grammar.decode and parser.BOOK_ALIASES) without changing them.

Usage:
    .venv/bin/python obsidian-plugin/export.py OUT_DIR [--db PATH]

OUT_DIR is normally the plugin's data folder inside a vault:
    <vault>/.obsidian/plugins/bybletoolz/data

Output:
    meta.json              books, aliases, verse counts, data version
    kjv.json.gz            KJV text of every verse (for cross-reference previews)
    books/<Book>.json.gz   per-book: 5 translations, words, xrefs, notes
    lexicon/greek.json.gz  full Strong's entries, read when a word is tapped
    lexicon/hebrew.json.gz
"""
import argparse
import gzip
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from modules.grammar import decode as decode_grammar  # noqa: E402
from modules.parser import BOOK_ALIASES  # noqa: E402

DATA_VERSION = 1
TRANSLATIONS = ["KJV", "ASV", "BSB", "YLT", "BBE"]

# Non-KJV translations store a few books under a different name.
BOOK_NAME_FIXES = {"Revelation of John": "Revelation"}


# ── Helpers (copies of exeg.py's private helpers; the CLI is left as is) ──────

def tag_label(support_ref):
    """rc://*/ta/man/translate/figs-metaphor → 'figs metaphor'."""
    if not support_ref:
        return ""
    m = re.search(r"/([^/]+)$", support_ref)
    return m.group(1).replace("-", " ").replace("_", " ") if m else ""


_RC_LINK = re.compile(r"\[\[rc://[^\]]*/([^\]/]+)\]\]")
_FILE_LINK = re.compile(r"\[([^\]]+)\]\((?!https?://[^.)])[^)\s]*\.md\)")


def clean_note(note):
    """Make a note safe for Obsidian Markdown.

    - literal "\\n" sequences become real line breaks
    - [[rc://.../figs-metonymy]] becomes plain text, and
      [1:7](../01/07.md) keeps only its text, so Obsidian doesn't turn them
      into links to notes that don't exist (clicking one would create it)
    """
    note = note.replace("\\n", "\n").replace("<br>", "\n")
    note = _RC_LINK.sub(lambda m: m.group(1).replace("-", " "), note)
    note = _FILE_LINK.sub(r"\1", note)
    return note.strip()


def short_gloss(gloss, rich_gloss):
    return ((rich_gloss or gloss) or "").split(";")[0].strip()


def clean_definition(text):
    """Trim each line of a lexicon definition and drop blank lines.

    The rich definitions are indented with stray spaces; the line breaks
    between numbered senses are kept.
    """
    lines = [l.strip() for l in (text or "").replace("\r", "").split("\n")]
    return "\n".join(l for l in lines if l)


def write_gz(path, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(path, "wb", compresslevel=9) as f:
        f.write(raw)
    return os.path.getsize(path)


# ── Export ────────────────────────────────────────────────────────────────────

def export(db_path, out_dir):
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = con.cursor()

    # Book order as stored (canonical order, Genesis → Revelation)
    cur.execute(
        "SELECT book, MIN(rowid) FROM verses WHERE translation='KJV' "
        "GROUP BY book ORDER BY MIN(rowid)"
    )
    books = [r[0] for r in cur.fetchall()]
    book_index = {b: i for i, b in enumerate(books)}

    # Verse counts per chapter
    verse_counts = {b: [] for b in books}
    cur.execute(
        "SELECT book, chapter, MAX(verse) FROM verses "
        "GROUP BY book, chapter ORDER BY book, chapter"
    )
    for book, ch, maxv in cur.fetchall():
        book = BOOK_NAME_FIXES.get(book, book)
        if book not in verse_counts:
            continue
        counts = verse_counts[book]
        while len(counts) < ch:
            counts.append(0)
        counts[ch - 1] = max(counts[ch - 1], maxv)

    # Aliases: everything in parser.BOOK_ALIASES, grouped by book
    aliases = {b: [] for b in books}
    for alias, book in BOOK_ALIASES.items():
        if book in aliases:
            aliases[book].append(alias)

    os.makedirs(os.path.join(out_dir, "books"), exist_ok=True)

    # KJV-only file: {bookIndex: [[v1, v2, ...] per chapter]}
    kjv = {str(i): [[""] * n for n in verse_counts[b]] for b, i in book_index.items()}
    cur.execute("SELECT book, chapter, verse, text FROM verses WHERE translation='KJV'")
    for book, ch, v, text in cur.fetchall():
        kjv[str(book_index[book])][ch - 1][v - 1] = text
    sizes = {"kjv.json.gz": write_gz(os.path.join(out_dir, "kjv.json.gz"), kjv)}

    for book in books:
        # chapters[ch][v] = {"t": {...}, "w": [...], "x": [...], "n": [...]}
        chapters = [
            [{"t": {}, "w": [], "x": [], "n": []} for _ in range(n)]
            for n in verse_counts[book]
        ]

        spare = {"t": {}, "w": [], "x": [], "n": []}  # sink for out-of-range rows

        def slot(ch, v):
            if 1 <= ch <= len(chapters) and 1 <= v <= len(chapters[ch - 1]):
                return chapters[ch - 1][v - 1]
            return spare

        # 1. Passage text (same query shape as passage.py / exeg.py)
        names = [book] + [k for k, v in BOOK_NAME_FIXES.items() if v == book]
        cur.execute(
            "SELECT chapter, verse, translation, text FROM verses "
            f"WHERE book IN ({','.join('?' * len(names))}) "
            "ORDER BY chapter, verse, translation",
            names,
        )
        for ch, v, trans, text in cur.fetchall():
            if trans in TRANSLATIONS:
                slot(ch, v)["t"][trans] = text

        # 2. Original-language words (same query as exeg.py)
        cur.execute(
            """
            SELECT vw.chapter, vw.verse, vw.word_position, s.number, s.language,
                   s.word, s.transliteration, s.gloss, s.rich_gloss, vw.grammar
            FROM verse_words vw
            JOIN strongs s ON s.number = vw.strongs_number
            WHERE vw.book=?
            ORDER BY vw.chapter, vw.verse, vw.word_position
            """,
            (book,),
        )
        for ch, v, pos, num, lang, orig, translit, gloss, rich, gram in cur.fetchall():
            # [position, strongs, original, transliteration, form, gloss, lang]
            slot(ch, v)["w"].append([
                pos + 1, num or "", orig or "", translit or "",
                decode_grammar(gram, lang) or "", short_gloss(gloss, rich),
                "H" if lang == "Hebrew" else "G",
            ])

        # 3. Cross-references, stored as [bookIndex, chapter, verse]
        cur.execute(
            """
            SELECT from_chapter, from_verse, to_book, to_chapter, to_verse
            FROM xrefs WHERE from_book=?
            ORDER BY from_chapter, from_verse, to_book, to_chapter, to_verse
            """,
            (book,),
        )
        for ch, v, to_book, to_ch, to_v in cur.fetchall():
            if to_book in book_index:
                slot(ch, v)["x"].append([book_index[to_book], to_ch, to_v])

        # 4. Translation notes, stored as [quote, tag, note]
        cur.execute(
            """
            SELECT chapter, verse, quote, note, support_reference
            FROM translation_notes WHERE book=?
            ORDER BY chapter, verse, rowid
            """,
            (book,),
        )
        for ch, v, quote, note, support in cur.fetchall():
            slot(ch, v)["n"].append([quote or "", tag_label(support), clean_note(note)])

        name = f"{book}.json.gz"
        sizes[f"books/{name}"] = write_gz(
            os.path.join(out_dir, "books", name), {"book": book, "chapters": chapters}
        )

    # 5. Lexicon: {number: [word, transliteration, pronunciation, gloss, root, definition]}
    #    Same choice of fields as modules/lex.py: a custom lexicon entry wins,
    #    otherwise the rich gloss/definition when there is one.
    lexicon = {"greek": {}, "hebrew": {}}
    cur.execute(
        "SELECT number, language, word, transliteration, pronunciation, gloss, rich_gloss, "
        "definition, rich_definition, root FROM strongs"
    )
    for num, lang, word, translit, pron, gloss, rgloss, defn, rdefn, root in cur.fetchall():
        key = "hebrew" if lang == "Hebrew" else "greek"
        lexicon[key][num] = [
            word or "", translit or "", pron or "", ((rgloss or gloss) or "").strip(),
            (root or "").strip(), clean_definition(rdefn or defn),
        ]
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='custom_lexicon'")
    if cur.fetchone():
        cur.execute(
            "SELECT number, language, word, transliteration, gloss, definition, root "
            "FROM custom_lexicon ORDER BY id"
        )
        seen = set()
        for num, lang, word, translit, gloss, defn, root in cur.fetchall():
            if num in seen:  # the CLI takes the first match
                continue
            seen.add(num)
            key = "hebrew" if (lang == "Hebrew" or num.startswith("H")) else "greek"
            old = lexicon[key].get(num)
            lexicon[key][num] = [
                word or "", translit or "", old[2] if old else "", (gloss or "").strip(),
                (root or "").strip(), clean_definition(defn),
            ]
    os.makedirs(os.path.join(out_dir, "lexicon"), exist_ok=True)
    for key, entries in lexicon.items():
        sizes[f"lexicon/{key}.json.gz"] = write_gz(
            os.path.join(out_dir, "lexicon", f"{key}.json.gz"), entries
        )

    con.close()

    meta = {
        "version": DATA_VERSION,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "translations": TRANSLATIONS,
        "books": [
            {"name": b, "aliases": sorted(aliases[b]), "verses": verse_counts[b]}
            for b in books
        ],
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    return sizes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out_dir", help="Folder to write the data files into")
    ap.add_argument("--db", default=os.path.join(REPO, "bible.db"), help="Path to bible.db")
    args = ap.parse_args()

    if not os.path.exists(args.db):
        sys.exit(f"bible.db not found at {args.db}. Run setup/build_db.py first.")

    sizes = export(args.db, args.out_dir)
    total = sum(sizes.values())
    largest = sorted(sizes.items(), key=lambda kv: -kv[1])[:3]
    print(f"Wrote {len(sizes)} files to {args.out_dir} ({total / 1048576:.1f} MB)")
    for name, size in largest:
        print(f"  {name}: {size / 1048576:.1f} MB")


if __name__ == "__main__":
    main()
