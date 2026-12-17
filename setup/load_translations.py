"""
Loads four additional public-domain translations from scrollmapper/bible_databases:
  ASV  — American Standard Version (1901)
  BSB  — Berean Standard Bible (modern, CC BY)
  YLT  — Young's Literal Translation (1898)
  BBE  — Bible in Basic English (1949/1964)
"""
import json
import urllib.request
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "translations")

TRANSLATIONS = {
    "ASV": "https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/ASV.json",
    "BSB": "https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/BSB.json",
    "YLT": "https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/YLT.json",
    "BBE": "https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/BBE.json",
}


def download():
    os.makedirs(DATA_DIR, exist_ok=True)
    for abbrev, url in TRANSLATIONS.items():
        path = os.path.join(DATA_DIR, f"{abbrev}.json")
        if os.path.exists(path):
            print(f"    {abbrev}.json already exists, skipping.")
            continue
        print(f"    Downloading {abbrev}...")
        urllib.request.urlretrieve(url, path)
    print("  Done.")


_ROMAN_PREFIX = {
    "I ": "1 ", "II ": "2 ", "III ": "3 ",
}


# Book names in the scrollmapper files that differ from the KJV names
_BOOK_RENAMES = {
    "Revelation of John": "Revelation",
}


def _normalize_book(name):
    """Rewrite book names to match KJV: Roman-numeral prefixes (I Samuel →
    1 Samuel) and whole-name differences (Revelation of John → Revelation)."""
    if name in _BOOK_RENAMES:
        return _BOOK_RENAMES[name]
    for roman, arabic in _ROMAN_PREFIX.items():
        if name.startswith(roman):
            return arabic + name[len(roman):]
    return name


def fix_book_names(cur):
    """Repair a database built before _BOOK_RENAMES existed.

    Returns the number of verses renamed. Safe to run more than once.
    """
    renamed = 0
    for old, new in _BOOK_RENAMES.items():
        cur.execute(
            "UPDATE OR IGNORE verses SET book=? WHERE book=?", (new, old)
        )
        renamed += cur.rowcount
        # Anything left would duplicate a verse already stored under the new name
        cur.execute("DELETE FROM verses WHERE book=?", (old,))
    return renamed


def load(cur):
    total = 0
    for abbrev in TRANSLATIONS:
        path = os.path.join(DATA_DIR, f"{abbrev}.json")
        if not os.path.exists(path):
            print(f"  {abbrev}: file not found, skipping.")
            continue

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        rows = []
        for book in data.get("books", []):
            book_name = _normalize_book(book["name"])
            for chapter in book.get("chapters", []):
                ch_num = int(chapter["chapter"])
                for v in chapter.get("verses", []):
                    rows.append((book_name, ch_num, int(v["verse"]), v["text"].strip(), abbrev))

        cur.executemany(
            "INSERT OR IGNORE INTO verses (book, chapter, verse, text, translation) VALUES (?,?,?,?,?)",
            rows,
        )
        print(f"  {abbrev}: loaded {len(rows):,} verses.")
        total += len(rows)

    print(f"  Translations total: {total:,} verses.")


if __name__ == "__main__":
    # Repair an existing bible.db without rebuilding it:
    #   .venv/bin/python setup/load_translations.py --fix-names
    import sqlite3
    import sys

    if "--fix-names" not in sys.argv[1:]:
        sys.exit("Usage: python setup/load_translations.py --fix-names")
    db_path = os.path.join(os.path.dirname(__file__), "..", "bible.db")
    if not os.path.exists(db_path):
        sys.exit("bible.db not found. Run setup/build_db.py first.")
    con = sqlite3.connect(db_path)
    n = fix_book_names(con.cursor())
    con.commit()
    con.close()
    print(f"Renamed {n:,} verses to KJV book names.")
