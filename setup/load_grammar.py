"""
Patches grammar tags into an existing bible.db without a full rebuild.

Safe to run on a live database — it only adds/updates the `grammar` column
on `verse_words`. Commentary, custom imports, and all other tables are
untouched.

Usage:
    python setup/load_grammar.py
"""
import re
import os
import sqlite3

DATA_DIR  = os.path.join(os.path.dirname(__file__), "..", "data")
MORPH_DIR = os.path.join(DATA_DIR, "morphhb")
DB_PATH   = os.path.join(os.path.dirname(__file__), "..", "bible.db")

TAGNT_FILES = ["tagnt_mat_jhn.txt", "tagnt_act_rev.txt"]

TAGNT_BOOK_MAP = {
    "41_Mat": "Matthew", "42_Mrk": "Mark", "43_Luk": "Luke", "44_Jhn": "John",
    "45_Act": "Acts", "46_Rom": "Romans", "47_1Co": "1 Corinthians",
    "48_2Co": "2 Corinthians", "49_Gal": "Galatians", "50_Eph": "Ephesians",
    "51_Php": "Philippians", "52_Col": "Colossians", "53_1Th": "1 Thessalonians",
    "54_2Th": "2 Thessalonians", "55_1Ti": "1 Timothy", "56_2Ti": "2 Timothy",
    "57_Tit": "Titus", "58_Phm": "Philemon", "59_Heb": "Hebrews",
    "60_Jas": "James", "61_1Pe": "1 Peter", "62_2Pe": "2 Peter",
    "63_1Jn": "1 John", "64_2Jn": "2 John", "65_3Jn": "3 John",
    "66_Jud": "Jude", "67_Rev": "Revelation",
}

HEBREW_BOOKS = [
    ("Gen", "Genesis"), ("Exod", "Exodus"), ("Lev", "Leviticus"),
    ("Num", "Numbers"), ("Deut", "Deuteronomy"), ("Josh", "Joshua"),
    ("Judg", "Judges"), ("Ruth", "Ruth"), ("1Sam", "1 Samuel"),
    ("2Sam", "2 Samuel"), ("1Kgs", "1 Kings"), ("2Kgs", "2 Kings"),
    ("1Chr", "1 Chronicles"), ("2Chr", "2 Chronicles"), ("Ezra", "Ezra"),
    ("Neh", "Nehemiah"), ("Esth", "Esther"), ("Job", "Job"),
    ("Ps", "Psalms"), ("Prov", "Proverbs"), ("Eccl", "Ecclesiastes"),
    ("Song", "Song of Solomon"), ("Isa", "Isaiah"), ("Jer", "Jeremiah"),
    ("Lam", "Lamentations"), ("Ezek", "Ezekiel"), ("Dan", "Daniel"),
    ("Hos", "Hosea"), ("Joel", "Joel"), ("Amos", "Amos"),
    ("Obad", "Obadiah"), ("Jonah", "Jonah"), ("Mic", "Micah"),
    ("Nah", "Nahum"), ("Hab", "Habakkuk"), ("Zeph", "Zephaniah"),
    ("Hag", "Haggai"), ("Zech", "Zechariah"), ("Mal", "Malachi"),
]


def _parse_lemma(raw):
    """Extract first numeric Strong's number from morphhb lemma attribute."""
    for part in raw.replace("/", " ").split():
        part = part.strip("abcdefABCDEF")
        if part.isdigit():
            return f"H{int(part)}"
    return None


def _migrate(cur):
    cur.execute("PRAGMA table_info(verse_words)")
    cols = {row[1] for row in cur.fetchall()}
    if "grammar" not in cols:
        cur.execute("ALTER TABLE verse_words ADD COLUMN grammar TEXT DEFAULT ''")
        print("  Added grammar column to verse_words.")


def _load_hebrew_grammar(cur):
    print("  Patching Hebrew grammar tags...")
    total = 0

    for code, book_name in HEBREW_BOOKS:
        path = os.path.join(MORPH_DIR, f"{code}.xml")
        if not os.path.exists(path):
            continue

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        current_ch = current_v = 0
        pos = 0
        updates = []

        for m in re.finditer(
            r'<verse osisID="[^.]+\.(\d+)\.(\d+)"|(<w\b[^>]+>)',
            content,
        ):
            if m.group(1):
                current_ch = int(m.group(1))
                current_v  = int(m.group(2))
                pos = 0
            elif m.group(3) and current_ch:
                wtag    = m.group(3)
                lemma_m = re.search(r'lemma="([^"]+)"', wtag)
                morph_m = re.search(r'morph="([^"]+)"', wtag)
                if lemma_m:
                    strongs = _parse_lemma(lemma_m.group(1))
                    morph   = morph_m.group(1) if morph_m else ''
                    if strongs and morph:
                        updates.append((morph, book_name, current_ch, current_v, pos))
                    if strongs:
                        pos += 1

        cur.executemany(
            "UPDATE verse_words SET grammar=? WHERE book=? AND chapter=? AND verse=? AND word_position=?",
            updates,
        )
        total += len(updates)

    print(f"  Hebrew: patched {total:,} grammar tags.")
    return total


def _load_greek_grammar(cur):
    print("  Patching Greek grammar tags...")
    total = 0

    for filename in TAGNT_FILES:
        path = os.path.join(DATA_DIR, filename)
        if not os.path.exists(path):
            continue

        verse_pos = {}
        updates   = []

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith(("\t", " ", "#", "=")):
                    continue
                parts = line.split("\t")
                if len(parts) < 6:
                    continue

                ref         = parts[0].strip()
                strongs_raw = parts[4].strip()
                grammar_raw = parts[5].strip()

                if not strongs_raw.startswith("G") or not grammar_raw:
                    continue

                dot_parts = ref.split(".")
                if len(dot_parts) != 3:
                    continue
                book_name = TAGNT_BOOK_MAP.get(dot_parts[0])
                if not book_name:
                    continue
                try:
                    ch = int(dot_parts[1])
                    v  = int(dot_parts[2])
                except ValueError:
                    continue

                key = (book_name, ch, v)
                pos = verse_pos.get(key, 0)
                verse_pos[key] = pos + 1

                # Normalize Strong's to match what's in the DB
                first = strongs_raw.split("+")[0].split("=")[0]
                try:
                    strongs = "G" + str(int(first[1:]))
                except ValueError:
                    continue

                updates.append((grammar_raw, book_name, ch, v, pos))

        cur.executemany(
            "UPDATE verse_words SET grammar=? WHERE book=? AND chapter=? AND verse=? AND word_position=?",
            updates,
        )
        total += len(updates)

    print(f"  Greek: patched {total:,} grammar tags.")
    return total


def load(cur):
    _migrate(cur)
    _load_hebrew_grammar(cur)
    _load_greek_grammar(cur)


if __name__ == "__main__":
    print("Patching grammar tags into existing bible.db...")
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    load(cur)
    con.commit()
    con.close()
    print("Done.")
