"""
Repairs the Hebrew data of an existing bible.db without a full rebuild:

  - Hebrew words move to KJV verse numbers (KJV Isaiah 9:6 is 9:5 in Hebrew)
  - words whose lexicon entry was skipped get their full definition

Only verse_words (Hebrew rows) and the rich_* columns of strongs change.
Uses the source files build_db.py already downloaded. Safe to run again.

Usage:
    python setup/fix_hebrew.py
"""
import os
import sqlite3
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)

from setup import load_rich_lexicon, load_verse_words  # noqa: E402

if __name__ == "__main__":
    db = os.path.join(ROOT, "bible.db")
    if not os.path.exists(db):
        sys.exit("bible.db not found. Run setup/build_db.py first.")
    con = sqlite3.connect(db)
    with con:  # all or nothing
        cur = con.cursor()
        load_verse_words.reload_hebrew(cur)
        load_rich_lexicon.load(cur)
    con.close()
    print("Done.")
