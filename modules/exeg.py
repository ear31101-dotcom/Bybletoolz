import re
import sqlite3
from rich.rule import Rule
from rich.table import Table

from modules.grammar import decode as decode_grammar
from modules.console import make_console

console = make_console()


def _migrate(cur):
    """Add translation_notes table if the DB predates this feature."""
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='translation_notes'"
    )
    if not cur.fetchone():
        cur.execute("""
            CREATE TABLE IF NOT EXISTS translation_notes (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                book             TEXT NOT NULL,
                chapter          INTEGER NOT NULL,
                verse            INTEGER NOT NULL,
                quote            TEXT,
                occurrence       INTEGER DEFAULT 1,
                note             TEXT NOT NULL,
                support_reference TEXT
            )
        """)
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_tn_ref ON translation_notes (book, chapter, verse)"
        )


def _tag_label(support_ref):
    """Extract a short human-readable category from a SupportReference URI."""
    if not support_ref:
        return ""
    # rc://*/ta/man/translate/figs-metaphor → figs-metaphor
    m = re.search(r"/([^/]+)$", support_ref)
    if m:
        slug = m.group(1)
        # convert slug to title-case words
        return slug.replace("-", " ").replace("_", " ")
    return ""


def _render_note_text(note):
    """Strip markdown bold/italic markers for plain terminal display."""
    note = re.sub(r"\*\*(.+?)\*\*", r"\1", note)
    note = re.sub(r"\*(.+?)\*", r"\1", note)
    return note


def display(parsed, db_path):
    global console
    console = make_console()
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    _migrate(cur)

    book    = parsed["book"]
    chapter = parsed["chapter"]
    v_start = parsed["verse_start"]
    v_end   = parsed["verse_end"] or v_start

    if not book or chapter is None or v_start is None:
        console.print()
        console.print("  [yellow]Exeg requires a verse reference.[/yellow]")
        console.print("  [dim]Example:  byble Gen 1:1 Exeg[/dim]")
        console.print()
        con.close()
        return

    ref = (
        f"{book} {chapter}:{v_start}"
        if v_start == v_end
        else f"{book} {chapter}:{v_start}–{v_end}"
    )

    console.print()
    console.rule(f"[bold cyan]{ref}  —  Exegetical Guide[/bold cyan]", style="dim")
    console.print()

    # ── 1. Passage text (all available translations) ─────────────────────────
    TRANSLATIONS = ["KJV", "ASV", "BSB", "YLT", "BBE"]
    cur.execute(
        """
        SELECT translation, verse, text
        FROM verses
        WHERE book=? AND chapter=? AND verse BETWEEN ? AND ?
        ORDER BY verse, translation
        """,
        (book, chapter, v_start, v_end),
    )
    verse_rows = cur.fetchall()

    if not verse_rows:
        console.print(f"  [red]Verse not found: {ref}[/red]")
        con.close()
        return

    # group by verse
    by_verse = {}
    for trans, vnum, text in verse_rows:
        by_verse.setdefault(vnum, {})[trans] = text

    console.rule("[bold]Passage[/bold]", style="dim blue")
    console.print()

    for vnum in sorted(by_verse):
        verse_label = f"  [bold yellow]{vnum}[/bold yellow]"
        kjv_text = by_verse[vnum].get("KJV", "")
        console.print(f"{verse_label}  {kjv_text}")
        for t in TRANSLATIONS:
            if t == "KJV":
                continue
            alt = by_verse[vnum].get(t)
            if alt and alt != kjv_text:
                console.print(f"     [dim]{t}:[/dim]  [dim]{alt}[/dim]")
        console.print()

    # ── 2. Original-language words (Strong's + morphology) ──────────────────
    cur.execute(
        """
        SELECT vw.word_position, s.number, s.language, s.word,
               s.transliteration, s.gloss, s.rich_gloss, vw.grammar
        FROM verse_words vw
        JOIN strongs s ON s.number = vw.strongs_number
        WHERE vw.book=? AND vw.chapter=? AND vw.verse BETWEEN ? AND ?
        ORDER BY vw.verse, vw.word_position
        """,
        (book, chapter, v_start, v_end),
    )
    word_rows = cur.fetchall()

    if word_rows:
        console.rule("[bold]Original Language[/bold]", style="dim blue")
        console.print()

        decoded = [
            (pos, num, lang, orig, translit, gloss, rich_gloss,
             decode_grammar(gram, lang))
            for pos, num, lang, orig, translit, gloss, rich_gloss, gram in word_rows
        ]
        has_gram = any(r[7] for r in decoded)

        table = Table(
            show_header=True, header_style="bold dim", box=None,
            padding=(0, 2), expand=True,
        )
        table.add_column("#",        style="dim",    justify="right", min_width=2)
        table.add_column("Strong's", style="yellow", min_width=7)
        table.add_column("Original", style="bold",   min_width=8)
        table.add_column("Translit.", style="cyan",  min_width=10)
        if has_gram:
            table.add_column("Form",  style="blue",  min_width=16)
        table.add_column("Gloss",     style="green", ratio=1)

        for pos, num, lang, orig, translit, gloss, rich_gloss, form in decoded:
            short_gloss = ((rich_gloss or gloss) or "").split(";")[0].strip()
            row_data = [str(pos + 1), num or "", orig or "", translit or ""]
            if has_gram:
                row_data.append(form or "")
            row_data.append(short_gloss)
            table.add_row(*row_data)

        console.print(table)
        console.print()

    # ── 3. Cross-references ───────────────────────────────────────────────────
    xref_rows = []
    for vnum in range(v_start, v_end + 1):
        cur.execute(
            """
            SELECT x.to_book, x.to_chapter, x.to_verse, v.text
            FROM xrefs x
            LEFT JOIN verses v
              ON v.book=x.to_book AND v.chapter=x.to_chapter AND v.verse=x.to_verse
              AND v.translation='KJV'
            WHERE x.from_book=? AND x.from_chapter=? AND x.from_verse=?
            ORDER BY x.to_book, x.to_chapter, x.to_verse
            """,
            (book, chapter, vnum),
        )
        xref_rows.extend(cur.fetchall())

    if xref_rows:
        console.rule("[bold]Cross-References[/bold]", style="dim blue")
        console.print()
        for to_book, to_ch, to_v, to_text in xref_rows:
            to_ref = f"{to_book} {to_ch}:{to_v}"
            console.print(f"  [yellow]{to_ref:<22}[/yellow]  [dim]{to_text or ''}[/dim]")
        console.print()

    # ── 4. Translation notes (unfoldingWord) ──────────────────────────────────
    cur.execute(
        """
        SELECT verse, quote, occurrence, note, support_reference
        FROM translation_notes
        WHERE book=? AND chapter=? AND verse BETWEEN ? AND ?
        ORDER BY verse, rowid
        """,
        (book, chapter, v_start, v_end),
    )
    note_rows = cur.fetchall()

    if note_rows:
        console.rule("[bold]Translation Notes[/bold]", style="dim blue")
        console.print()
        current_verse = None
        for vnum, quote, occ, note, support_ref in note_rows:
            if v_start != v_end and vnum != current_verse:
                console.print(f"  [bold yellow]Verse {vnum}[/bold yellow]")
                console.print()
                current_verse = vnum
            tag = _tag_label(support_ref)
            if quote:
                header = f"  [bold]{quote}[/bold]"
                if tag:
                    header += f"  [dim]({tag})[/dim]"
                console.print(header)
            elif tag:
                console.print(f"  [dim]({tag})[/dim]")
            clean_note = _render_note_text(note)
            console.print(f"  {clean_note}")
            console.print()
    else:
        console.print("  [dim]No translation notes available for this passage.[/dim]")
        console.print(
            "  [dim]Run setup/build_db.py to download unfoldingWord translation notes.[/dim]"
        )
        console.print()

    con.close()
    console.rule(style="dim")
    console.print()
