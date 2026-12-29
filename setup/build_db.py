"""
Run this once to build bible.db from open public domain datasets.
Usage: python setup/build_db.py
"""
import sqlite3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from setup import load_verses, load_strongs, load_xref, load_verse_words, load_translations, load_rich_lexicon, load_translation_notes

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "bible.db")


def create_tables(cur):
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS verses (
            book        TEXT NOT NULL,
            chapter     INTEGER NOT NULL,
            verse       INTEGER NOT NULL,
            text        TEXT NOT NULL,
            translation TEXT DEFAULT 'KJV',
            PRIMARY KEY (book, chapter, verse, translation)
        );

        CREATE TABLE IF NOT EXISTS strongs (
            number          TEXT PRIMARY KEY,
            language        TEXT,
            word            TEXT,
            transliteration TEXT,
            pronunciation   TEXT,
            gloss           TEXT,
            definition      TEXT,
            root            TEXT
        );

        CREATE TABLE IF NOT EXISTS verse_words (
            book            TEXT NOT NULL,
            chapter         INTEGER NOT NULL,
            verse           INTEGER NOT NULL,
            word_position   INTEGER NOT NULL,
            english_word    TEXT,
            strongs_number  TEXT,
            grammar         TEXT,
            PRIMARY KEY (book, chapter, verse, word_position)
        );

        CREATE TABLE IF NOT EXISTS xrefs (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            from_book    TEXT NOT NULL,
            from_chapter INTEGER NOT NULL,
            from_verse   INTEGER NOT NULL,
            to_book      TEXT NOT NULL,
            to_chapter   INTEGER NOT NULL,
            to_verse     INTEGER NOT NULL,
            UNIQUE (from_book, from_chapter, from_verse, to_book, to_chapter, to_verse)
        );

        CREATE TABLE IF NOT EXISTS translation_notes (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            book             TEXT NOT NULL,
            chapter          INTEGER NOT NULL,
            verse            INTEGER NOT NULL,
            quote            TEXT,
            occurrence       INTEGER DEFAULT 1,
            note             TEXT NOT NULL,
            support_reference TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_verses_ref    ON verses (book, chapter, verse);
        CREATE INDEX IF NOT EXISTS idx_xref_from     ON xrefs (from_book, from_chapter, from_verse);
        CREATE INDEX IF NOT EXISTS idx_vw_strongs    ON verse_words (strongs_number);
        CREATE INDEX IF NOT EXISTS idx_vw_word       ON verse_words (english_word);
        CREATE INDEX IF NOT EXISTS idx_tn_ref        ON translation_notes (book, chapter, verse);
    """)


def main():
    print("\n=== Bybletools DB Builder ===\n")

    print("[1/7] Downloading source data...")
    load_verses.download()
    load_strongs.download()
    load_xref.download()
    load_verse_words.download()
    print("  Downloading additional translations...")
    load_translations.download()
    print("  Downloading rich lexicons (BDB/Thayer's)...")
    load_rich_lexicon.download()
    print("  Downloading translation notes (unfoldingWord en_tn)...")
    load_translation_notes.download()

    print("\n[2/7] Creating database schema...")
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    create_tables(cur)
    con.commit()
    print("  Tables created.")

    print("\n[3/7] Loading verse text...")
    load_verses.load(cur)
    con.commit()

    print("\n[4/7] Loading Strong's lexicon and morphology...")
    load_strongs.load(cur)
    con.commit()
    load_xref.load(cur)
    con.commit()
    load_verse_words.load(cur)
    con.commit()

    print("\n[5/7] Loading additional translations...")
    load_translations.load(cur)
    renamed = load_translations.fix_book_names(cur)
    if renamed:
        print(f"  Renamed {renamed:,} verses to KJV book names.")
    fixed = load_translations.fix_ylt_typos(cur)
    if fixed:
        print(f"  Corrected typos in {fixed:,} YLT verses.")
    con.commit()

    print("\n[6/7] Loading rich lexicons (BDB/Thayer's)...")
    load_rich_lexicon.load(cur)
    con.commit()

    print("\n[7/7] Loading translation notes...")
    load_translation_notes.load(cur)
    con.commit()

    print("\nFinalizing...")
    cur.execute("PRAGMA optimize;")
    con.close()

    size_mb = os.path.getsize(DB_PATH) / (1024 * 1024)
    print(f"\n  bible.db created — {size_mb:.1f} MB")
    print("\n=== Done! Run: python study.py John 3:16 ===\n")


if __name__ == "__main__":
    main()
