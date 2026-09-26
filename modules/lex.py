import re
import sqlite3
from rich.table import Table
from rich.rule import Rule
from rich.text import Text

from modules.grammar import decode as decode_grammar
from modules.console import make_console

console = make_console()


def _migrate(cur):
    """Add columns if the DB predates them."""
    cur.execute("PRAGMA table_info(strongs)")
    strongs_cols = {row[1] for row in cur.fetchall()}
    if "pronunciation" not in strongs_cols:
        cur.execute("ALTER TABLE strongs ADD COLUMN pronunciation TEXT DEFAULT ''")

    cur.execute("PRAGMA table_info(verse_words)")
    vw_cols = {row[1] for row in cur.fetchall()}
    if "grammar" not in vw_cols:
        cur.execute("ALTER TABLE verse_words ADD COLUMN grammar TEXT DEFAULT ''")


def _has_custom_lexicon(cur):
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='custom_lexicon'")
    return cur.fetchone() is not None


def _custom_lookup(cur, number):
    """Return a custom lexicon row (9-column format) for a Strong's number, or None."""
    cur.execute(
        "SELECT number, language, word, transliteration, gloss, definition, root, NULL, NULL "
        "FROM custom_lexicon WHERE number=? LIMIT 1",
        (number,),
    )
    return cur.fetchone()


def display(parsed, db_path):
    global console
    console = make_console()
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    _migrate(cur)

    book        = parsed["book"]
    chapter     = parsed["chapter"]
    verse       = parsed["verse_start"]
    target_word = parsed["word"]

    # book/chapter scope with a Strong's number — definition + occurrence list
    if target_word and re.match(r'^[HhGg]\d+$', target_word) and verse is None:
        _show_scoped_strongs(cur, target_word, book, chapter)
        con.close()
        return

    # fetch verse text
    cur.execute(
        "SELECT text FROM verses WHERE book=? AND chapter=? AND verse=?",
        (book, chapter, verse),
    )
    row = cur.fetchone()
    if not row:
        console.print(f"[red]Verse not found: {book} {chapter}:{verse}[/red]")
        con.close()
        return

    verse_text = row[0]
    ref = f"{book} {chapter}:{verse}"

    console.print()
    console.rule(f"[bold cyan]{ref}  —  Lexicon[/bold cyan]", style="dim")
    console.print()
    console.print(f'  [dim]"{verse_text}"[/dim]')
    console.print()

    if target_word:
        _show_word(cur, target_word, ref, parsed["book"])
    else:
        _show_all_words(cur, book, chapter, verse, ref)

    con.close()


OT_BOOKS = {
    "Genesis","Exodus","Leviticus","Numbers","Deuteronomy","Joshua","Judges","Ruth",
    "1 Samuel","2 Samuel","1 Kings","2 Kings","1 Chronicles","2 Chronicles","Ezra",
    "Nehemiah","Esther","Job","Psalms","Proverbs","Ecclesiastes","Song of Solomon",
    "Isaiah","Jeremiah","Lamentations","Ezekiel","Daniel","Hosea","Joel","Amos",
    "Obadiah","Jonah","Micah","Nahum","Habakkuk","Zephaniah","Haggai","Zechariah","Malachi",
}


def _show_scoped_strongs(cur, word, book, chapter):
    """Show lexicon entry + scoped occurrence list for a direct Strong's number at book/chapter scope."""
    number = word.upper()

    if book and chapter:
        scope_label = f"{book} chapter {chapter}"
    elif book:
        scope_label = book
    else:
        scope_label = "Full Bible"

    console.print()
    console.rule(f"[bold cyan]{scope_label}  —  Lexicon  {number}[/bold cyan]", style="dim")
    console.print()

    # lexicon entry
    row = _custom_lookup(cur, number) if _has_custom_lexicon(cur) else None
    if not row:
        cur.execute(
            "SELECT number, language, word, transliteration, gloss, definition, root, rich_gloss, rich_definition, pronunciation "
            "FROM strongs WHERE number=?",
            (number,),
        )
        row = cur.fetchone()

    if not row:
        console.print(f"  [yellow]Strong's number '{number}' not found.[/yellow]")
        console.print()
        return

    _render_entry(row)

    # occurrence list
    if book and chapter:
        cur.execute(
            """
            SELECT vw.chapter, vw.verse, v.text
            FROM verse_words vw
            JOIN verses v ON v.book=vw.book AND v.chapter=vw.chapter AND v.verse=vw.verse
            WHERE vw.strongs_number=? AND vw.book=? AND vw.chapter=?
              AND v.translation='KJV'
            ORDER BY vw.chapter, vw.verse
            """,
            (number, book, chapter),
        )
    elif book:
        cur.execute(
            """
            SELECT vw.chapter, vw.verse, v.text
            FROM verse_words vw
            JOIN verses v ON v.book=vw.book AND v.chapter=vw.chapter AND v.verse=vw.verse
            WHERE vw.strongs_number=? AND vw.book=?
              AND v.translation='KJV'
            ORDER BY vw.chapter, vw.verse
            """,
            (number, book),
        )
    else:
        cur.execute(
            """
            SELECT vw.book || ' ' || vw.chapter, vw.verse, v.text
            FROM verse_words vw
            JOIN verses v ON v.book=vw.book AND v.chapter=vw.chapter AND v.verse=vw.verse
            WHERE vw.strongs_number=?
              AND v.translation='KJV'
            ORDER BY vw.book, vw.chapter, vw.verse
            """,
            (number,),
        )

    occurrences = cur.fetchall()

    if not occurrences:
        console.print(f"  [dim]No occurrences of {number} found in {scope_label}.[/dim]")
        console.print()
        return

    console.rule(f"[dim]Occurrences in {scope_label}  ({len(occurrences)})[/dim]", style="dim")
    console.print()

    from rich.table import Table
    table = Table(show_header=False, box=None, padding=(0, 2), expand=True)
    table.add_column("Ref",  style="yellow", min_width=20)
    table.add_column("Text", style="white", ratio=1)

    for ch_or_ref, verse_num, text in occurrences:
        if book and not chapter:
            ref_str = f"{book} {ch_or_ref}:{verse_num}"
        elif book and chapter:
            ref_str = f"{book} {ch_or_ref}:{verse_num}"
        else:
            ref_str = f"{ch_or_ref}:{verse_num}"
        table.add_row(ref_str, text)

    console.print(table)
    console.print()
    console.rule(style="dim")
    console.print()


def _show_word(cur, word, ref, book=""):
    # Parse the verse ref first — used by both Strong's number and English word paths
    ref_parts = ref.split()
    cv        = ref_parts[-1]
    book_name = " ".join(ref_parts[:-1]) if len(ref_parts) > 2 else ref_parts[0]
    try:
        ch, v = cv.split(":")
        ch, v = int(ch), int(v)
    except ValueError:
        ch = v = None

    # Direct Strong's number lookup: H7225 or G3056
    if re.match(r'^[HhGg]\d+$', word):
        number = word.upper()
        row = _custom_lookup(cur, number) if _has_custom_lexicon(cur) else None
        if not row:
            cur.execute(
                "SELECT number, language, word, transliteration, gloss, definition, root, rich_gloss, rich_definition, pronunciation FROM strongs WHERE number=?",
                (number,),
            )
            row = cur.fetchone()
        if row:
            # Fetch grammar tag for this specific occurrence in the verse
            gram = ""
            if ch and v:
                cur.execute(
                    "SELECT grammar FROM verse_words WHERE book=? AND chapter=? AND verse=? AND strongs_number=? LIMIT 1",
                    (book_name, ch, v, number),
                )
                gram_row = cur.fetchone()
                gram = gram_row[0] if gram_row else ""
            _render_entry(row, grammar_tag=gram)
        else:
            console.print(f"[yellow]Strong's number '{number}' not found in lexicon.[/yellow]")
        return

    word_clean = word.lower().strip(".,;:!?\"'")
    stems = _word_stems(word_clean)

    row = None

    if ch and v:
        # Get all Strong's entries for this verse, search gloss within that candidate set
        cur.execute(
            """
            SELECT s.number, s.language, s.word, s.transliteration, s.gloss, s.definition, s.root, s.rich_gloss, s.rich_definition, s.pronunciation, vw.grammar
            FROM verse_words vw
            JOIN strongs s ON s.number = vw.strongs_number
            WHERE vw.book=? AND vw.chapter=? AND vw.verse=?
            ORDER BY vw.word_position
            """,
            (book_name, ch, v),
        )
        candidates = cur.fetchall()
        row = _best_match(candidates, stems)

    if not row:
        # Check custom lexicon by gloss before falling back to built-in
        if _has_custom_lexicon(cur):
            for stem in stems:
                cur.execute(
                    "SELECT number, language, word, transliteration, gloss, definition, root, NULL, NULL, '' "
                    "FROM custom_lexicon WHERE LOWER(gloss) LIKE ? LIMIT 1",
                    (f"%{stem}%",),
                )
                row = cur.fetchone()
                if row:
                    break

    if not row:
        # Fallback: search all of Strong's, prefer correct testament language
        prefer_lang = "Hebrew" if book in OT_BOOKS else "Greek"
        row = _gloss_search(cur, stems, prefer_lang)
    if not row:
        row = _gloss_search(cur, stems, None)

    if not row:
        console.print(f"[yellow]No lexicon entry found for '{word}'.[/yellow]")
        console.print("[dim]Try using the root form (e.g. 'create' instead of 'created').[/dim]")
        return

    _render_entry(row)


def _show_all_words(cur, book, chapter, verse, ref):
    cur.execute(
        """
        SELECT vw.word_position, s.number, s.language, s.word,
               s.transliteration, s.pronunciation, s.gloss, s.rich_gloss,
               vw.grammar
        FROM verse_words vw
        JOIN strongs s ON s.number = vw.strongs_number
        WHERE vw.book=? AND vw.chapter=? AND vw.verse=?
        ORDER BY vw.word_position
        """,
        (book, chapter, verse),
    )
    rows = cur.fetchall()

    if not rows:
        console.print("[yellow]No lexicon data mapped for this verse yet.[/yellow]")
        return

    # Decode grammar tags for all rows
    decoded = [
        (pos, num, lang, orig, translit, pron, gloss, rich_gloss,
         decode_grammar(gram, lang))
        for pos, num, lang, orig, translit, pron, gloss, rich_gloss, gram in rows
    ]

    has_pron = any(r[5] for r in decoded)
    has_gram = any(r[8] for r in decoded)

    table = Table(show_header=True, header_style="bold dim", box=None, padding=(0, 2), expand=True)
    table.add_column("#",        style="dim",     justify="right", min_width=2)
    table.add_column("Strong's", style="yellow",  min_width=7)
    table.add_column("Lang",     style="dim",     min_width=6)
    table.add_column("Original", style="bold",    min_width=8)
    table.add_column("Translit.", style="cyan",   min_width=10)
    if has_pron:
        table.add_column("Phonetic",  style="magenta", min_width=10)
    if has_gram:
        table.add_column("Form",      style="blue",    min_width=16)
    table.add_column("Gloss",    style="green", ratio=1)

    for pos, num, lang, orig, translit, pron, gloss, rich_gloss, form in decoded:
        display_gloss = rich_gloss or gloss
        short_gloss = (display_gloss or "").split(";")[0].strip()
        row_data = [str(pos + 1), num or "", lang or "", orig or "", translit or ""]
        if has_pron:
            row_data.append(pron or "")
        if has_gram:
            row_data.append(form or "")
        row_data.append(short_gloss)
        table.add_row(*row_data)

    console.print(table)
    console.print()
    console.rule(style="dim")
    console.print()


def _best_match(candidates, stems):
    """Pick the candidate whose gloss or definition best matches one of the stems."""
    for stem in stems:
        for row in candidates:
            gloss = (row[4] or "").lower()
            defn  = (row[5] or "").lower()
            combined = gloss + " " + defn
            # prefer whole-word match first
            if re.search(r'\b' + re.escape(stem) + r'\b', combined):
                return row
        # fallback: substring match
        for row in candidates:
            combined = ((row[4] or "") + " " + (row[5] or "")).lower()
            if stem in combined:
                return row
    return None


def _word_stems(word):
    """Return a list of search stems from most to least specific."""
    stems = [word]
    for suffix in ("ed", "ing", "eth", "est", "s", "th", "d"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            stems.append(word[: -len(suffix)])
    return list(dict.fromkeys(stems))  # deduplicate while preserving order


def _gloss_search(cur, stems, language):
    for stem in stems:
        # Prefer entries where the stem appears as a whole word (space-bounded or comma/semi-colon)
        # Order: exact word boundary match first, then shorter glosses (more specific)
        lang_clause = "AND language=?" if language else ""
        params_boundary = [f"% {stem} %", f"% {stem},%", f"% {stem};%", stem + " %"]

        if language:
            cur.execute(
                f"SELECT number, language, word, transliteration, gloss, definition, root, rich_gloss, rich_definition, pronunciation FROM strongs "
                f"WHERE (LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ?) "
                f"{lang_clause} ORDER BY LENGTH(gloss) LIMIT 1",
                (*params_boundary, language),
            )
        else:
            cur.execute(
                f"SELECT number, language, word, transliteration, gloss, definition, root, rich_gloss, rich_definition, pronunciation FROM strongs "
                f"WHERE (LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ? OR LOWER(gloss) LIKE ?) "
                f"ORDER BY LENGTH(gloss) LIMIT 1",
                tuple(params_boundary),
            )
        row = cur.fetchone()
        if row:
            return row
    return None


def _render_entry(row, grammar_tag=""):
    number, language, word, translit, gloss, definition, root, rich_gloss, rich_definition, *extra = row
    pron = extra[0] if extra else ""
    # Grammar tag may come from the row itself (11th column) or from the caller
    if len(extra) > 1:
        grammar_tag = extra[1] or grammar_tag

    display_gloss = rich_gloss or gloss
    display_def   = rich_definition or definition

    # Header: number  word  SBL-translit  (phonetic)  (language)
    header = f"  [yellow]{number}[/yellow]  [bold]{word}[/bold]  [cyan]{translit}[/cyan]"
    if pron:
        header += f"  [magenta]({pron})[/magenta]"
    header += f"  [dim]({language})[/dim]"
    console.print(header)

    # Decoded grammatical form on its own line
    if grammar_tag:
        form = decode_grammar(grammar_tag, language)
        if form:
            console.print(f"  [blue]Form:[/blue]   {form}")

    console.print()
    if display_gloss:
        console.print(f"  [green]Gloss:[/green]  {display_gloss}")
    if root:
        console.print(f"  [green]Root:[/green]   {root}")
    if display_def:
        console.print()
        console.print(f"  [green]Definition:[/green]")
        console.print(f"  {display_def}")

    console.print()
    console.rule(style="dim")
    console.print()
