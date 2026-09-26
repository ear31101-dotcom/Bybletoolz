"""
Download and load unfoldingWord Translation Notes (en_tn) into translation_notes table.
License: CC BY-SA 4.0  https://git.door43.org/unfoldingWord/en_tn
"""
import os
import csv
import urllib.request
import io

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "tn")

BASE_URL = "https://git.door43.org/unfoldingWord/en_tn/raw/branch/master"

# Maps parser canonical book names → unfoldingWord file suffix
BOOK_CODES = {
    "Genesis": "GEN", "Exodus": "EXO", "Leviticus": "LEV", "Numbers": "NUM",
    "Deuteronomy": "DEU", "Joshua": "JOS", "Judges": "JDG", "Ruth": "RUT",
    "1 Samuel": "1SA", "2 Samuel": "2SA", "1 Kings": "1KI", "2 Kings": "2KI",
    "1 Chronicles": "1CH", "2 Chronicles": "2CH", "Ezra": "EZR", "Nehemiah": "NEH",
    "Esther": "EST", "Job": "JOB", "Psalms": "PSA", "Proverbs": "PRO",
    "Ecclesiastes": "ECC", "Song of Solomon": "SNG", "Isaiah": "ISA",
    "Jeremiah": "JER", "Lamentations": "LAM", "Ezekiel": "EZK", "Daniel": "DAN",
    "Hosea": "HOS", "Joel": "JOL", "Amos": "AMO", "Obadiah": "OBA",
    "Jonah": "JON", "Micah": "MIC", "Nahum": "NAM", "Habakkuk": "HAB",
    "Zephaniah": "ZEP", "Haggai": "HAG", "Zechariah": "ZEC", "Malachi": "MAL",
    "Matthew": "MAT", "Mark": "MRK", "Luke": "LUK", "John": "JHN",
    "Acts": "ACT", "Romans": "ROM", "1 Corinthians": "1CO", "2 Corinthians": "2CO",
    "Galatians": "GAL", "Ephesians": "EPH", "Philippians": "PHP",
    "Colossians": "COL", "1 Thessalonians": "1TH", "2 Thessalonians": "2TH",
    "1 Timothy": "1TI", "2 Timothy": "2TI", "Titus": "TIT", "Philemon": "PHM",
    "Hebrews": "HEB", "James": "JAS", "1 Peter": "1PE", "2 Peter": "2PE",
    "1 John": "1JN", "2 John": "2JN", "3 John": "3JN", "Jude": "JUD",
    "Revelation": "REV",
}


def download():
    os.makedirs(DATA_DIR, exist_ok=True)
    total = len(BOOK_CODES)
    for i, (book, code) in enumerate(BOOK_CODES.items(), 1):
        fname = f"tn_{code}.tsv"
        path = os.path.join(DATA_DIR, fname)
        if os.path.exists(path):
            continue
        url = f"{BASE_URL}/{fname}"
        print(f"  [{i}/{total}] Downloading {fname}...")
        try:
            urllib.request.urlretrieve(url, path)
        except Exception as e:
            print(f"  WARNING: Could not download {fname}: {e}")
    print("  Translation notes download complete.")


def load(cur):
    rows = []
    for book, code in BOOK_CODES.items():
        fname = f"tn_{code}.tsv"
        path = os.path.join(DATA_DIR, fname)
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f, delimiter="\t")
            for row in reader:
                ref = row.get("Reference", "").strip()
                # skip book/chapter intros (front:intro, 1:intro, etc.)
                if not ref or "intro" in ref.lower():
                    continue
                parts = ref.split(":")
                if len(parts) != 2:
                    continue
                try:
                    chapter = int(parts[0])
                    verse = int(parts[1])
                except ValueError:
                    continue
                note = row.get("Note", "").strip()
                quote = row.get("Quote", "").strip()
                occurrence = row.get("Occurrence", "").strip()
                support_ref = row.get("SupportReference", "").strip()
                if not note:
                    continue
                try:
                    occ_int = int(occurrence) if occurrence else 1
                except ValueError:
                    occ_int = 1
                rows.append((book, chapter, verse, quote, occ_int, note, support_ref))

    cur.executemany(
        """INSERT OR IGNORE INTO translation_notes
           (book, chapter, verse, quote, occurrence, note, support_reference)
           VALUES (?,?,?,?,?,?,?)""",
        rows,
    )
    print(f"  Loaded {len(rows):,} translation notes.")
