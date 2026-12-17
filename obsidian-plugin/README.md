# Bybletoolz: Obsidian Plugin Version

**Version 0.1.0** · Obsidian 1.4.0 or newer · desktop and mobile

This folder is the Obsidian plugin version of Bybletoolz. It brings two Bybletoolz modes into your notes:

- **Passage**: a verse range or whole chapter in one translation
- **Exeg**: the exegetical guide for a single verse (passage, original language, cross-references, translation notes)

Type one verse and you get Exeg; type more than one and you get Passage.

The terminal version of Bybletoolz (the rest of this repository) is unchanged by the plugin. The plugin never runs Python. Instead, `export.py` turns `bible.db` into compressed data files (about 24 MB) that sit inside the vault and sync with it, so the plugin works offline on a phone or tablet too.

## Install into a vault

Requires Node.js, plus the Bybletoolz `.venv` with `bible.db` built (see the main [README](../README.md)).

```bash
obsidian-plugin/install.sh "/path/to/vault"
```

This builds the plugin, copies it to `<vault>/.obsidian/plugins/bybletoolz/` and exports the data into its `data/` folder. Then in Obsidian: **Settings → Community plugins → turn on Bybletoolz**.

On first start the plugin creates a **Bybletoolz Guide** note in the vault with instructions for everyday use.

## Using it

- **Insert a study box:** click the book icon in the ribbon, or run **Bybletoolz: Insert study**. A box appears in the note at the cursor.
- **Type a reference** such as `Jn 3:16`, `Jn 3:16-17` or `Jn 3`. The result appears under the box as you type, and the line under the field says whether you'll get Exeg or Passage. For a Passage, pick the translation from the menu next to the field.
- **Press Enter or click away** and the reference is saved into the note, so the study is there next time. Underneath, each box is a small `byble` code block:

  ````
  ```byble
  Jn 3:16
  ```
  ````

  Put one reference per line to get one box per line.
- **Tap a cross-reference** in an Exeg study to open that verse in the same box.
- **Tap a Greek or Hebrew word** (or its Strong's number) in the Original Language table to see its full lexicon entry under the table: pronunciation, form in this verse, gloss, root and the full definition. Strong's numbers in the root can be tapped too.

## Update the data only

After rebuilding `bible.db`:

```bash
.venv/bin/python obsidian-plugin/export.py "/path/to/vault/.obsidian/plugins/bybletoolz/data"
```

## Development

```bash
cd obsidian-plugin
npm install
npm run dev        # rebuild main.js on every change
npm run build      # type-check and build for release
```

Tests:

```bash
.venv/bin/python obsidian-plugin/test_export.py                       # export matches bible.db
BYBLE_DATA=/path/to/exported/data npm test --prefix obsidian-plugin   # parser and Markdown output
```

## Layout

| Path | What it is |
|---|---|
| `manifest.json` | Plugin id, name and version |
| `src/main.ts` | Commands, ribbon button, `byble` code blocks, settings |
| `src/ref.ts` | Reference parsing and the one-verse → Exeg rule |
| `src/data.ts` | Loads the data files (works on mobile) |
| `src/render.ts` | Builds the Passage and Exeg Markdown |
| `src/block.ts` | The live study box and the word-definition panel |
| `src/lexicon.ts` | Finds Strong's numbers in a lexicon entry's root |
| `src/blockedit.ts` | Finds a box's `byble` block in the note to save the reference |
| `src/guide.ts` | The Bybletoolz Guide note |
| `styles.css` | Plugin styles |
| `test/` | Parser and Markdown tests |
| `export.py` | Writes `meta.json`, `kjv.json.gz`, `books/<Book>.json.gz` and `lexicon/{greek,hebrew}.json.gz` from `bible.db` |
| `test_export.py` | Checks the export against the database |
| `install.sh` | Build, copy and export into a vault in one step |

## Credits

Translation notes: [unfoldingWord](https://www.unfoldingword.org/), CC BY-SA 4.0.
