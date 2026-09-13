# Modules — Architecture Overview

This folder contains all study mode logic for Bybletoolz. Each module is responsible for one concern and communicates through a shared `parsed` dictionary produced by `parser.py`.

---

## Request Lifecycle

```
study.py  →  parser.py  →  [mode module]  →  SQLite (bible.db)  →  rich terminal output
```

1. `study.py` receives raw CLI arguments (`sys.argv`)
2. `parser.py` validates and structures them into a `parsed` dict
3. `study.py` routes to the correct mode module based on `parsed["mode"]`
4. The mode module queries `bible.db` and renders output via the `rich` library

---

## `parser.py`

Parses raw CLI tokens into a structured dict:

```python
{
    "book":        str | None,   # e.g. "Genesis"
    "chapter":     int | None,
    "verse_start": int | None,
    "verse_end":   int | None,
    "mode":        str | None,   # "lex" | "con" | "cross" | "exeg" | None
    "word":        str | None,   # Strong's number or English word
    "cross_style": str,          # "flat" | "grp"
    "translation": str,          # "KJV" | "ASV" | "BSB" | "YLT" | "BBE"
    "error":       str | None,
}
```

Supports six reference scopes:

| Input | Scope |
|-------|-------|
| `byble Gen Exeg` | Book only |
| `byble Gen 1 Exeg` | Chapter only |
| `byble Gen 1:1 Lex` | Single verse |
| `byble Gen 1:1-5 Con` | Verse range |
| `byble Con H7225` | Mode-first, no reference (full Bible) |
| `byble Exeg` | Mode-only, no book (article browser) |

---

## `passage.py`

Renders Bible text with no mode keyword. Handles single verse, verse range, and full chapter display. Respects the `translation` field.

**Key tables:** `verses`

---

## `lex.py` — Lexicon

Displays the original Hebrew or Greek words for a verse, with Strong's numbers, transliteration, gloss, and full BDB/Thayer definitions.

Supports scoped lookups:
- Verse scope: shows the word's entry from the lexicon
- Chapter/book scope: also lists every verse in that scope where the word appears

Two transliteration schemes are shown side by side:

| Column | Scheme | Source |
|--------|--------|--------|
| **Translit.** (cyan) | SBL academic | `transliteration` column — from openscriptures JS |
| **Phonetic** (magenta) | Strong's original 1890 phonetic | `pronunciation` column — from morphgnt XML (CC0) |

A **Form** column (blue) shows the decoded morphological form of each word as it appears in context — distinct from the dictionary lemma. Decoding is handled by `grammar.py`.

| Language | Data source | Fields decoded |
|----------|-------------|----------------|
| Greek | TAGNT grammar column (`verse_words.grammar`) | POS, case, number, gender; tense, voice, mood, person for verbs |
| Hebrew | morphhb morph attribute (`verse_words.grammar`) | POS, verbal stem (Qal/Niphal/Piel/Hiphil…), aspect, person, gender, number, state |

Both `pronunciation` and `grammar` columns are added by migration at runtime if the DB predates them (`_migrate()`). For existing DBs, run `setup/load_grammar.py` to populate grammar tags without a full rebuild.

**Key tables:** `verse_words`, `strongs`, `verses`

---

## `grammar.py` — Morphology Decoder

Decodes raw grammar tags from two source formats into human-readable strings for display in `lex.py`.

**Greek** — Robinson's morphology (TAGNT):
- Nouns/adjectives: `N-NSM` → `Noun · Nom · Sg · Masc`
- Finite verbs: `V-AAI-3S` → `Verb · Aor · Act · Ind · 3rd Sg`
- Participles: `V-PAP-NSM` → `Verb · Pres · Act · Ptcp · Nom · Sg · Masc`
- Infinitives: `V-AAN` → `Verb · Aor · Act · Inf`

**Hebrew** — OSIS morph (morphhb):
- Nouns: `HNcmpa` → `Noun · Masc · Pl · Abs`
- Verbs: `HVqp3ms` → `Verb · Qal · Pf · 3rd · Masc · Sg`
- Compound tags (`HR/Ncfsa`, `HVqrmsc/Sp1cs`) are resolved by selecting the most lexically rich segment (verb > noun > adjective > prefix/suffix)

**Public entry point:** `decode(tag, language) → str`

---

## `con.py` — Concordance

Traces a Hebrew or Greek root across the Bible by Strong's number or by resolving an English word to its root within the current scope.

English-to-Strong's resolution uses a combined text + gloss filter to avoid false matches (e.g. accusative particles that appear in every verse).

**Key tables:** `verse_words`, `strongs`, `verses`

---

## `cross.py` — Cross-References

Displays thematically and textually linked passages for a verse or range. Supports flat list (`flat`) and grouped-by-source (`grp`) display styles.

**Key tables:** `cross_references`

---

## `exeg.py` — Exegesis / Commentary

Displays imported commentary notes matched to the requested scope. Four scope modes:

| Scope | Query logic |
|-------|-------------|
| No book (`byble Exeg`) | Lists all standalone articles across sources; user selects one to read |
| Book (`byble Gen Exeg`) | Fetches notes stored at `chapter=0, verse=0` (book introductions) |
| Chapter (`byble Gen 1 Exeg`) | Fetches notes where `chapter <= target <= chapter_end` |
| Verse/range | Fetches notes overlapping `[v_start, v_end]` using `(chapter * 1000 + verse)` arithmetic for cross-chapter ranges |

Performs a migration check at runtime to add `verse_end`, `chapter_end`, and `article_title` columns if the database predates them.

**Key tables:** `commentary`, `commentary_sources`

---

## `importer.py`

Handles all `byble import` subcommands. Detects file format automatically:

| Format | Detection |
|--------|-----------|
| Simple CSV | `book`, `chapter`, `verse`, `text` columns present |
| Advanced Structured CSV | `chapter_start` column present |
| XLSX | `.xlsx` file extension (same layout detection inside) |
| e-Sword commentary (`.cmtx`) | SQLite file with `Commentary` table |

**Advanced Structured CSV** supports four `assignment_source` values:

| Value | Behaviour |
|-------|-----------|
| `explicit_scope` | Row anchored to specific chapter/verse range |
| `carried_scope` | Inherits scope from previous `explicit_scope` row |
| `book_introduction` | Stored at `chapter=0, verse=0`; shown at book scope |
| `article` | Standalone thematic article; `book` column = `"Article"`, title in `chapter_start` |

Re-importing a source with the same name deletes the old notes first before inserting the new ones.

**Key tables:** `commentary`, `commentary_sources`, `cross_references`, `custom_strongs`

---

## Database Schema (Key Tables)

| Table | Description |
|-------|-------------|
| `verses` | Full Bible text across all translations |
| `strongs` | Strong's Hebrew and Greek lexicon entries; `transliteration` = SBL, `pronunciation` = Strong's original phonetic |
| `verse_words` | Word-level tagging; `strongs_number` links to lexicon, `grammar` holds raw morph tag decoded by `grammar.py` |
| `cross_references` | 430,000+ verse cross-reference pairs |
| `commentary` | Imported exegetical notes — verse, book intro, and article rows |
| `commentary_sources` | Metadata and book coverage per imported source |

---

## Adding a New Mode

1. Create `modules/mymode.py` with a `display(parsed, db_path)` function
2. Add the mode keyword to `MODES` in `parser.py`
3. Add a routing branch in `study.py`
