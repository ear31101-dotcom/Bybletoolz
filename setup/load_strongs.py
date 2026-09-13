import json
import re
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
import os

HEBREW_URL  = "https://raw.githubusercontent.com/openscriptures/strongs/master/hebrew/strongs-hebrew-dictionary.js"
GREEK_URL   = "https://raw.githubusercontent.com/openscriptures/strongs/master/greek/strongs-greek-dictionary.js"
# morphgnt XML carries Strong's original phonetic pronunciation for all Greek entries
GREEK_XML_URL = "https://raw.githubusercontent.com/morphgnt/strongs-dictionary-xml/master/strongsgreek.xml"

DATA_DIR    = os.path.join(os.path.dirname(__file__), "..", "data")
HEBREW_PATH = os.path.join(DATA_DIR, "strongs_hebrew.js")
GREEK_PATH  = os.path.join(DATA_DIR, "strongs_greek.js")
GREEK_XML_PATH = os.path.join(DATA_DIR, "strongsgreek.xml")


def download():
    os.makedirs(DATA_DIR, exist_ok=True)
    for path, url, label in [(HEBREW_PATH, HEBREW_URL, "Hebrew"), (GREEK_PATH, GREEK_URL, "Greek")]:
        if os.path.exists(path):
            print(f"  strongs_{label.lower()}.json already exists, skipping.")
            continue
        print(f"  Downloading Strong's {label} lexicon...")
        urllib.request.urlretrieve(url, path)
        print(f"  Done.")
    if os.path.exists(GREEK_XML_PATH):
        print(f"  strongsgreek.xml already exists, skipping.")
    else:
        print(f"  Downloading Strong's Greek XML (phonetic pronunciations)...")
        urllib.request.urlretrieve(GREEK_XML_URL, GREEK_XML_PATH)
        print(f"  Done.")


def load(cur):
    total = 0
    for path, language in [(HEBREW_PATH, "Hebrew"), (GREEK_PATH, "Greek")]:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        # strip JS wrapper: "var strongsXxxDictionary = {...}; module.exports = ..."
        match = re.search(r'=\s*(\{.*\})\s*;?\s*(?:module\.exports)?', raw, re.DOTALL)
        if not match:
            print(f"  Could not parse {path}")
            continue
        data = json.loads(match.group(1))

        rows = []
        for number, entry in data.items():
            word       = entry.get("lemma", "")
            translit   = entry.get("xlit", "") or entry.get("translit", "")
            # Hebrew has both xlit (SBL) and pron (Strong's original phonetic)
            pron       = entry.get("pron", "")
            gloss      = entry.get("strongs_def", "") or entry.get("kjv_def", "")
            definition = entry.get("strongs_def", "")
            root       = ""
            if "derivation" in entry:
                root = entry["derivation"][:120]

            rows.append((number, language, word, translit, pron, gloss[:300], definition[:1000], root))

        cur.executemany(
            "INSERT OR IGNORE INTO strongs (number, language, word, transliteration, pronunciation, gloss, definition, root) VALUES (?,?,?,?,?,?,?,?)",
            rows,
        )
        total += len(rows)
        print(f"  Loaded {len(rows):,} {language} entries.")

    print(f"  Total: {total:,} lexicon entries.")

    # ── Greek phonetic pronunciations from morphgnt XML ───────────────────────
    # The openscriptures Greek JS only has SBL translit. The morphgnt XML also
    # carries Strong's original phonetic pronunciation (e.g. "el'-eng-khos").
    if os.path.exists(GREEK_XML_PATH):
        tree = ET.parse(GREEK_XML_PATH)
        pron_rows = []
        for entry in tree.getroot().iter("entry"):
            raw_num = entry.get("strongs", "").lstrip("0") or "0"
            pron_el = entry.find("pronunciation")
            if pron_el is not None:
                pron = pron_el.get("strongs", "")
                if pron:
                    pron_rows.append((pron, f"G{raw_num}"))
        cur.executemany(
            "UPDATE strongs SET pronunciation=? WHERE number=?",
            pron_rows,
        )
        print(f"  Loaded {len(pron_rows):,} Greek phonetic pronunciations from XML.")

    # ── STEPBible extended Greek entries (G6XXX, G7XXX, G9XXX, G2XXXX) ────────
    # These cover Greek words in NA manuscripts that Strong's never numbered.
    # Source: the same TAGNT files used for word tagging — columns:
    #   ref | flag | word_form | gloss | strongs_num | grammar | lemma | lemma_gloss | ...
    tagnt_paths = [
        os.path.join(DATA_DIR, "tagnt_mat_jhn.txt"),
        os.path.join(DATA_DIR, "tagnt_act_rev.txt"),
    ]
    extended = {}  # number → (lemma, gloss)
    for path in tagnt_paths:
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = line.split("\t")
                if len(parts) < 8:
                    continue
                ref = parts[0].strip()
                if not ref or ref.startswith("#"):
                    continue
                num    = parts[4].strip()
                lemma  = parts[6].strip()
                gloss  = parts[7].strip()
                if not num.startswith("G"):
                    continue
                try:
                    n = int(num[1:])
                except ValueError:
                    continue
                if n <= 5624:
                    continue  # standard Strong's — already loaded
                if num not in extended and lemma:
                    extended[num] = (lemma, gloss)

    if extended:
        ext_rows = [
            (num, "Greek", lemma, "", "", gloss, "", "STEPBible extended")
            for num, (lemma, gloss) in sorted(extended.items())
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO strongs (number, language, word, transliteration, pronunciation, gloss, definition, root) VALUES (?,?,?,?,?,?,?,?)",
            ext_rows,
        )
        print(f"  Loaded {len(ext_rows):,} STEPBible extended Greek entries (G6XXX–G2XXXX).")
