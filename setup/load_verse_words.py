"""
Populates verse_words by parsing:
  - Hebrew OT: openscriptures/morphhb (OSIS XML, one file per book)
  - Greek NT:  STEPBible TAGNT (tab-separated, two files covering full NT)
"""
import urllib.request
import re
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
MORPH_DIR = os.path.join(DATA_DIR, "morphhb")

# --- Hebrew OT: morphhb book filenames ---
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

MORPHHB_BASE = "https://raw.githubusercontent.com/openscriptures/morphhb/master/wlc"

# --- Greek NT: STEPBible TAGNT (two files) ---
TAGNT_FILES = {
    "tagnt_mat_jhn.txt": "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Older%20Formats/TAGNT%20Mat-Jhn%20-%20Translators%20Amalgamated%20Greek%20NT%20-%20STEPBible.org%20CC-BY.txt",
    "tagnt_act_rev.txt": "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Older%20Formats/TAGNT%20Act-Rev%20-%20Translators%20Amalgamated%20Greek%20NT%20-%20STEPBible.org%20CC-BY.txt",
}

# TAGNT book code → DB book name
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


def download():
    os.makedirs(MORPH_DIR, exist_ok=True)
    print("  Downloading Hebrew morphology (39 books)...")
    for code, _ in HEBREW_BOOKS:
        path = os.path.join(MORPH_DIR, f"{code}.xml")
        if os.path.exists(path):
            continue
        url = f"{MORPHHB_BASE}/{code}.xml"
        urllib.request.urlretrieve(url, path)
    print("  Done.")

    print("  Downloading Greek NT TAGNT (2 files)...")
    for filename, url in TAGNT_FILES.items():
        path = os.path.join(DATA_DIR, filename)
        if os.path.exists(path):
            print(f"    {filename} already exists, skipping.")
            continue
        print(f"    Downloading {filename}...")
        urllib.request.urlretrieve(url, path)
    print("  Done.")


def load(cur):
    total = 0
    total += _load_hebrew(cur)
    total += _load_greek(cur)
    print(f"  Total: {total:,} word-to-Strong's mappings loaded.")


# ── Hebrew ────────────────────────────────────────────────────────────────────

# Matches <w lemma="b/7225 c/430" ...>Hebrew text</w>
_W_TAG = re.compile(r'<w[^>]+lemma="([^"]+)"[^>]*>([^<]*)</w>', re.DOTALL)
_VERSE_TAG = re.compile(r'<verse osisID="(\w+)\.(\d+)\.(\d+)"')


def _parse_lemma(raw):
    """Extract first numeric Strong's number from morphhb lemma attribute."""
    # lemma can be "b/7225" or "1254 a" or "c/d/776" — take first number
    for part in raw.replace("/", " ").split():
        part = part.strip("abcdefABCDEF")
        if part.isdigit():
            return f"H{int(part)}"
    return None


_HEBREW_TOKEN = re.compile(
    r'<verse osisID="[^.]+\.(\d+)\.(\d+)"|<note[^>]*>KJV:[^.<]+\.(\d+)\.(\d+)[^<]*</note>|(<w\b[^>]+>)'
)


def _hebrew_book_rows(content, book_name):
    """
    Rows (book, chapter, verse, position, strongs, morph) in KJV verse numbering.

    Hebrew Bibles number some verses differently: KJV Isaiah 9:6 is 9:5 in the
    Hebrew. morphhb marks each such place with <note>KJV:Isa.9.6</note>. Words
    after a note belong to the verse it names, also when it falls mid-verse.

    Psalm titles are part of KJV verse 1. When the Hebrew gives a title verses
    of its own (Psalm 51:1-2), those have no note, so they are moved here.
    """
    title_ends = {}  # psalm → Hebrew verse where KJV verse 1 starts
    if book_name == "Psalms":
        here = None
        for m in _HEBREW_TOKEN.finditer(content):
            if m.group(1):
                here = (int(m.group(1)), int(m.group(2)))
            elif m.group(3) and int(m.group(4)) == 1 and int(m.group(3)) == here[0]:
                title_ends.setdefault(here[0], here[1])

    rows = []
    next_pos = {}
    target = None
    for m in _HEBREW_TOKEN.finditer(content):
        if m.group(1):
            ch, v = int(m.group(1)), int(m.group(2))
            target = (ch, 1) if v < title_ends.get(ch, 0) else (ch, v)
        elif m.group(3):
            target = (int(m.group(3)), int(m.group(4)))
        elif target:
            lemma_m = re.search(r'lemma="([^"]+)"', m.group(5))
            morph_m = re.search(r'morph="([^"]+)"', m.group(5))
            strongs = _parse_lemma(lemma_m.group(1)) if lemma_m else None
            if strongs:
                pos = next_pos.get(target, 0)
                next_pos[target] = pos + 1
                rows.append((book_name, *target, pos, strongs, morph_m.group(1) if morph_m else ""))
    return rows


def hebrew_rows():
    """All Hebrew word rows, in KJV verse numbering. Also used by load_grammar."""
    rows = []
    for code, book_name in HEBREW_BOOKS:
        path = os.path.join(MORPH_DIR, f"{code}.xml")
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            rows += _hebrew_book_rows(f.read(), book_name)
    return rows


def _load_hebrew(cur):
    rows = hebrew_rows()
    cur.executemany(
        "INSERT OR IGNORE INTO verse_words (book, chapter, verse, word_position, strongs_number, grammar) VALUES (?,?,?,?,?,?)",
        rows,
    )
    print(f"  Hebrew: loaded {len(rows):,} word mappings.")
    return len(rows)


def reload_hebrew(cur):
    """Replace the Hebrew rows of an existing database (fixes old verse numbers)."""
    missing = [c for c, _ in HEBREW_BOOKS if not os.path.exists(os.path.join(MORPH_DIR, f"{c}.xml"))]
    if missing:
        raise SystemExit(f"Missing Hebrew source files: {', '.join(missing)}. Run setup/build_db.py.")
    cur.execute("DELETE FROM verse_words WHERE strongs_number LIKE 'H%'")
    return _load_hebrew(cur)


# ── Greek ─────────────────────────────────────────────────────────────────────

def _load_greek(cur):
    rows = []

    for filename in TAGNT_FILES:
        path = os.path.join(DATA_DIR, filename)
        if not os.path.exists(path):
            continue

        verse_pos = {}  # (book, ch, v) → current position counter

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith(("\t", " ", "#", "=")):
                    continue
                parts = line.split("\t")
                if len(parts) < 5:
                    continue

                ref         = parts[0].strip()   # e.g. "41_Mat.001.001"
                strongs_raw = parts[4].strip()   # e.g. "G0976"
                grammar_raw = parts[5].strip()   if len(parts) > 5 else ""

                if not strongs_raw.startswith("G"):
                    continue

                # parse ref
                dot_parts = ref.split(".")
                if len(dot_parts) != 3:
                    continue
                book_code = dot_parts[0]
                book_name = TAGNT_BOOK_MAP.get(book_code)
                if not book_name:
                    continue
                try:
                    ch = int(dot_parts[1])
                    v = int(dot_parts[2])
                except ValueError:
                    continue

                key = (book_name, ch, v)
                pos = verse_pos.get(key, 0)
                verse_pos[key] = pos + 1

                # normalize Strong's: G0976 → G976, handle compounds like G2532+G1473
                first = strongs_raw.split("+")[0].split("=")[0]
                try:
                    strongs = "G" + str(int(first[1:]))
                except ValueError:
                    continue

                rows.append((book_name, ch, v, pos, strongs, grammar_raw))

    cur.executemany(
        "INSERT OR IGNORE INTO verse_words (book, chapter, verse, word_position, strongs_number, grammar) VALUES (?,?,?,?,?,?)",
        rows,
    )
    print(f"  Greek: loaded {len(rows):,} word mappings.")

    # ── Known tagging corrections ─────────────────────────────────────────────
    # These fix upstream errors in the STEPBible TAGNT source where a Strong's
    # number is out of range (Greek max G5624) or clearly misassigned.
    # Format: (book, chapter, verse, word_position, wrong_number, correct_number)
    corrections = [
        # 2 Tim 3:16 "reproof" — G6031 does not exist; correct is G1650 (ἔλεγχος)
        ("2 Timothy", 3, 16, 8, "G6031", "G1650"),
    ]
    fixed = 0
    for book, ch, v, pos, wrong, correct in corrections:
        cur.execute(
            "UPDATE verse_words SET strongs_number=? WHERE book=? AND chapter=? AND verse=? AND word_position=? AND strongs_number=?",
            (correct, book, ch, v, pos, wrong),
        )
        if cur.rowcount:
            fixed += 1
    if fixed:
        print(f"  Applied {fixed} tagging correction(s).")

    return len(rows)
