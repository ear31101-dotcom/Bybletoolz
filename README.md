# Bybletoolz

A local terminal-based Bible study tool. Stores the full Bible text, Strong's Hebrew and Greek lexicons, morphological word tagging, and 430,000+ cross-references in a single SQLite database. No internet connection needed after setup — all data stays on your machine.

## Features

| Mode  | Command example          | What it does                                          |
|-------|--------------------------|-------------------------------------------------------|
| **Passage** | `byble Gen 1:1`      | Display a verse, verse range, or full chapter         |
| **Lex**     | `byble Gen 1:1 Lex`  | Look up original-language words with Strong's numbers, SBL + phonetic transliteration, and decoded morphological form (case, gender, tense, voice, Hebrew verbal stem, etc.)  |
| **Con**     | `byble Gen 1:1 Con bara` | Trace a Hebrew/Greek root across the Bible        |
| **Cross**   | `byble Gen 1:1 Cross` | Show cross-references linked to a verse              |
| **Com**    | `byble Gen 1:1 Com` | Display imported commentary for a verse, chapter, or book |
| **Exeg**   | `byble Gen 1:1 Exeg` | Passage text, original language, cross-references, and translation notes in one view |

## Versions

| Version | Folder | What it is |
|---------|--------|------------|
| **Terminal** | this repository | The `byble` command-line tool, with all six modes |
| **Obsidian plugin** | [`obsidian-plugin/`](obsidian-plugin/) | Passage and single-verse Exeg inside Obsidian notes, on desktop and mobile. See [its README](obsidian-plugin/README.md) |

## Setup

**Requirements:** Python 3.10+

```bash
git clone https://github.com/ear31101-dotcom/Bybletoolz.git
cd Bybletoolz
python -m venv .venv && source .venv/bin/activate
pip install rich openpyxl
python setup/build_db.py
```

This downloads all source data and builds `bible.db` locally. Run once.

### Shell alias (optional)

Add to your `.zshrc` or `.bashrc`:

```bash
alias byble="cd /path/to/Bybletoolz && .venv/bin/python study.py"
```

## Translations

Five public-domain translations are included: `KJV`, `ASV`, `BSB`, `YLT`, `BBE`

```bash
byble John 3:16 YLT
```

## Exegetical Guide (Exeg)

`byble Gen 1:1 Exeg` combines four lenses in one view:

1. **Passage** — verse text in all five translations
2. **Original Language** — every tagged word with Strong's number, transliteration, morphological form, and gloss
3. **Cross-References** — linked parallel passages
4. **Translation Notes** — phrase-by-phrase exegetical notes from [unfoldingWord](https://www.unfoldingword.org/) (CC BY-SA 4.0), highlighting figures of speech, grammar issues, and cultural context

Translation notes are downloaded automatically by `setup/build_db.py`.

## Importing Commentary (Com)

Import any CSV or XLSX commentary source:

```bash
byble import com "Import Info/Commentary Library (gitignore)/my_commentary.csv" "Source Name"
byble import list
```

See [`Import Info/CSV_IMPORT_GUIDE.md`](Import%20Info/CSV_IMPORT_GUIDE.md) for how to structure import files.

## Import Info

| File | Description |
|------|-------------|
| `Import Info/CSV_IMPORT_GUIDE.md` | Guide to structuring CSV files for import |
| `Import Info/README.md` | This file |

> **Note:** `bible.db` and the `data/` folder are not tracked in git (too large). Run `setup/build_db.py` to generate them locally.

## Full Documentation

See [MANUAL.md](MANUAL.md) for complete command reference.
