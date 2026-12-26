"""
Loads richer lexicon definitions from STEPBible:
  TBESH — Hebrew (based on BDB / Brown-Driver-Briggs)
  TBESG — Greek  (based on Abbott-Smith / Thayer's tradition)

These replace the thin Strong's gloss with full scholarly definitions.
Fields are added to the existing strongs table as:
  rich_definition  — full expanded definition
  rich_gloss       — concise gloss from STEPBible
"""
import glob
import urllib.request
from collections import Counter
import re
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

HEBREW_URL = "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Lexicons/TBESH%20-%20Translators%20Brief%20lexicon%20of%20Extended%20Strongs%20for%20Hebrew%20-%20STEPBible.org%20CC%20BY.txt"
GREEK_URL  = "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Lexicons/TBESG%20-%20Translators%20Brief%20lexicon%20of%20Extended%20Strongs%20for%20Greek%20-%20STEPBible.org%20CC%20BY.txt"

MORPH_DIR = os.path.join(DATA_DIR, "morphhb")
HEBREW_PATH = os.path.join(DATA_DIR, "tbesh.txt")
GREEK_PATH  = os.path.join(DATA_DIR, "tbesg.txt")


def download():
    os.makedirs(DATA_DIR, exist_ok=True)
    for path, url, label in [(HEBREW_PATH, HEBREW_URL, "Hebrew TBESH"), (GREEK_PATH, GREEK_URL, "Greek TBESG")]:
        if os.path.exists(path):
            print(f"    {label} already exists, skipping.")
            continue
        print(f"    Downloading {label}...")
        urllib.request.urlretrieve(url, path)
    print("  Done.")


def _add_columns_if_needed(cur):
    existing = {row[1] for row in cur.execute("PRAGMA table_info(strongs)").fetchall()}
    if "rich_definition" not in existing:
        cur.execute("ALTER TABLE strongs ADD COLUMN rich_definition TEXT")
    if "rich_gloss" not in existing:
        cur.execute("ALTER TABLE strongs ADD COLUMN rich_gloss TEXT")


def _clean_html(text):
    """Strip HTML tags and clean up whitespace."""
    text = re.sub(r'<BR\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<b>(.*?)</b>', r'\1', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<i>(.*?)</i>', r'\1', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<ref=[\'"][^"\']*[\'"]>(.*?)</ref>', r'\1', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'__+', '  ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


SHORT_DEFINITION = 200  # below this, Strong's own definition is added


def _short(gloss):
    """'to come (in): come' → 'to come (in)'"""
    return gloss.split(":")[0].strip()


def _homonym_counts():
    """
    How often each homonym occurs in the Hebrew text: {("H5892", "b"): 1087, …}.
    morphhb writes them as lemma="5892 b", the lexicon as H5892b.
    """
    counts = Counter()
    for path in glob.glob(os.path.join(MORPH_DIR, "*.xml")):
        with open(path, encoding="utf-8") as f:
            for num, letter in re.findall(r'lemma="(?:[a-z]+/)*(\d+) ([a-z])"', f.read()):
                counts[f"H{int(num)}", letter] += 1
    return counts


def _merge_variants(entries, strongs_definition=""):
    """
    One (gloss, definition) for a number the lexicon only has sub-entries for.

    entries: (relation, type, gloss, definition). `relation` says how the
    sub-entry relates to another one ("a Meaning of", "a Name of") and is
    empty for a main sense. Types starting with "N:" are proper names.
    """
    words = [e for e in entries if not e[1].startswith("N:")]
    if not words:
        return _merge_names(entries)

    # An ordinary word ("to come") before place names made from it ("Lebo")
    words = [e for e in words if not e[2].lstrip("([")[:1].isupper()] or words
    main = [e for e in words if not e[0]] or words[:1]
    gloss = _short(main[0][2])

    senses = _senses(main)
    if len("".join(d for _, d in senses)) < 40:  # a stub: use the sub-meanings too
        senses = _senses(words)
    if len({g for g, _ in senses}) > 1:
        text = "\n\n".join(f"{g}:\n{d}" for g, d in senses)
    else:
        text = "\n".join(d for _, d in senses)
    if strongs_definition and len(text) < SHORT_DEFINITION:
        text = f"{text}\nStrong's: {strongs_definition.strip()}".strip()
    return gloss, text


def _senses(entries):
    """Distinct (gloss, definition) pairs, without the source's cross-reference lines."""
    out = []
    for _, _, gloss, defn in entries:
        repeats_gloss = re.match(r":[^\n]*\n\s*\d+\)", defn)  # ": peace" above "1) …"
        lines = defn.split("\n")[1:] if repeats_gloss else defn.split("\n")
        lines = [l.strip().lstrip(":").strip() for l in lines]
        lines = [l for l in lines if l and not l.startswith(("A sub-meaning of", "§ :"))]
        text = "\n".join(lines)
        if text and text not in [t for _, t in out]:
            out.append((_short(gloss), text))
    return out


def _merge_names(entries):
    """A name shared by several people or places: list them all."""
    seen = []
    for _, _, _, defn in entries:
        line = " ".join(defn.split())
        if line and line not in seen:
            seen.append(line)
    own = [l for l in seen if not l.startswith(("Another name of", "Another spelling of", "Combined with"))]
    seen = own or seen
    text = seen[0] if len(seen) == 1 else "\n".join(f"{i}) {d}" for i, d in enumerate(seen, 1))
    return _short(entries[0][2]), text


def load(cur):
    _add_columns_if_needed(cur)

    total_h = _load_file(cur, HEBREW_PATH, "H")
    total_g = _load_file(cur, GREEK_PATH,  "G")
    print(f"  Rich lexicon: updated {total_h:,} Hebrew + {total_g:,} Greek entries.")


def _load_file(cur, path, prefix):
    if not os.path.exists(path):
        print(f"  {path} not found, skipping.")
        return 0

    updates = {}
    variants = {}  # number → its sub-entries (H0001G, H1121a …), in file order

    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line or line.startswith(("=", "\t", " ", "#", "$", "-")):
                continue

            parts = line.split("\t")
            if len(parts) < 7:
                continue

            raw_number = parts[0].strip()   # e.g. H0001 or G0001
            raw_gloss  = parts[6].strip()   # concise gloss
            raw_def    = parts[7].strip() if len(parts) > 7 else ""

            # Normalize number: H0001 → H1, G0003 → G3, H1121a → H1121
            num_m = re.fullmatch(prefix + r"(\d+)([a-z]?)", raw_number)
            if not num_m:
                continue
            number = f"{prefix}{int(num_m.group(1))}"

            clean_def  = _clean_html(raw_def)
            clean_gloss = _clean_html(raw_gloss)

            # Sub-entries like H0001G are used below, only for numbers that
            # have no entry of their own
            raw_id = parts[1].strip()
            variant, _, relation = raw_id.partition("=")
            if num_m.group(2) or ("=" in raw_id and variant.strip() != raw_number):
                variants.setdefault(number, []).append(
                    (num_m.group(2), relation.strip(), parts[5].strip(), clean_gloss, clean_def)
                )
                continue

            if number not in updates:
                updates[number] = (clean_gloss, clean_def)

    counts = _homonym_counts() if prefix == "H" else Counter()
    strongs = dict(cur.execute("SELECT number, definition FROM strongs"))
    for number, entries in variants.items():
        if number not in updates:
            # commonest homonym first: H5892 is "city" far more than "excitement"
            entries.sort(key=lambda e: -counts[number, e[0]])
            entries = [e[1:] for e in entries]
            updates[number] = _merge_variants(entries, strongs.get(number) or "")

    rows = [(gloss, defn, num) for num, (gloss, defn) in updates.items()]
    cur.executemany(
        "UPDATE strongs SET rich_gloss=?, rich_definition=? WHERE number=?",
        rows,
    )
    return len(rows)
