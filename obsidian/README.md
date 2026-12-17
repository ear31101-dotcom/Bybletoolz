# Bybletoolz for Obsidian

An Obsidian plugin that brings two Bybletoolz modes into your notes, on desktop and mobile:

- **Passage**: a verse range or whole chapter in one translation
- **Exeg**: the exegetical guide for a single verse (passage, original language, cross-references, translation notes)

Type one verse and you get Exeg; type more than one and you get Passage.

The CLI is not changed by any of this. The plugin never runs Python. Instead, `export.py` turns `bible.db` into compressed data files (about 23 MB) that sit inside the vault and sync with it.

## Install into a vault

Requires Node.js and the Bybletoolz `.venv` with `bible.db` built.

```bash
obsidian/install.sh "/path/to/vault"
```

This builds the plugin, copies it to `<vault>/.obsidian/plugins/bybletoolz/` and exports the data into its `data/` folder. Then in Obsidian: **Settings → Community plugins → turn on Bybletoolz**.

On first start the plugin creates a **Bybletoolz Guide** note in the vault with instructions for everyday use.

## Update the data only

After rebuilding `bible.db`:

```bash
.venv/bin/python obsidian/export.py "/path/to/vault/.obsidian/plugins/bybletoolz/data"
```

## Development

```bash
cd obsidian/plugin
npm install
npm run dev        # rebuild main.js on every change
npm run build      # type-check and build for release
```

Tests:

```bash
.venv/bin/python obsidian/test_export.py                       # export matches bible.db
BYBLE_DATA=/path/to/exported/data npm test --prefix obsidian/plugin   # parser and Markdown output
```

## Layout

| Path | What it is |
|---|---|
| `export.py` | Writes `meta.json`, `kjv.json.gz` and `books/<Book>.json.gz` from `bible.db` |
| `test_export.py` | Checks the export against the database |
| `install.sh` | Build, copy and export into a vault in one step |
| `plugin/src/ref.ts` | Reference parsing and the one-verse → Exeg rule |
| `plugin/src/data.ts` | Loads the data files (works on mobile) |
| `plugin/src/render.ts` | Builds the Passage and Exeg Markdown |
| `plugin/src/modal.ts` | The study window |
| `plugin/src/guide.ts` | The Bybletoolz Guide note |
| `plugin/src/main.ts` | Commands, ribbon button, `byble` code blocks, settings |
