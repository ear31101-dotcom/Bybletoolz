// The "Bybletoolz Guide" note the plugin puts in the vault.

import { App, normalizePath, TFile } from "obsidian";

export const GUIDE_NAME = "Bybletoolz Guide.md";

export const GUIDE_MD = `---
tags:
  - bybletoolz
---

Bybletoolz puts a study box in your note. Type a Bible reference and the passage or study guide appears right underneath. It works offline on your computer, phone and tablet, from data stored inside this vault.

You can add your own notes to this page. The plugin won't overwrite it.

## Quick start

1. In a note, put the cursor where you want the study, then:
   - tap the **book icon** in the ribbon (on a phone, it's in the side menu), or
   - run **Bybletoolz: Insert study** from the command palette, or
   - add that command to the mobile toolbar in *Settings → Mobile*.
2. A study box appears. Type a reference in it, like \`Jn 3:16\`.
3. The result shows up under the box as you type. Press Enter or tap away, and the reference is saved in the note, so the study is there next time.

Try it here:

\`\`\`byble
Jn 3:16
\`\`\`

## One verse or many

The box picks what to show from the reference you type:

| You type | You get |
|---|---|
| One verse: \`Jn 3:16\` | **Exeg**, the exegetical guide for that verse |
| A range: \`Jn 3:16-17\` | **Passage**, the verses in one translation |
| A chapter: \`Jn 3\` | **Passage**, the whole chapter |

The line under the box tells you which one you'll get, for example *John 3:16–17 · 2 verses → Passage*.

## What Exeg shows

1. **Passage:** the KJV text, plus ASV, BSB, YLT and BBE wherever their wording differs.
2. **Original Language:** each Hebrew or Greek word with its Strong's number, transliteration, grammatical form and a short meaning. Tap a word or its Strong's number to see its full definition (see below).
3. **Cross-References:** related verses, with their KJV text. Tap one to study that verse in the same box.
4. **Translation Notes:** notes on phrases, figures of speech and context, from unfoldingWord (CC BY-SA 4.0).

Sections 2–4 start collapsed. Tap a heading to open it.

## Word definitions

In the Original Language table, tap a Hebrew or Greek word, or its Strong's number, to open its full lexicon entry under the table. The entry shows:

- the word, its transliteration and pronunciation
- **Form here:** its grammatical form in this verse
- **Gloss:** its short meaning
- **Root:** where the word comes from. Tap a Strong's number in the root to open that word; **← Back** returns to the one before.
- the full **definition**, with each sense on its own line

Tap another word to switch to it, or tap **✕** (or the same word again) to close the entry.

## Writing references

- Full names or abbreviations: \`John\`, \`Jn\`, \`Joh\`. Books with numbers work with or without a space: \`1 John\`, \`1Jn\`.
- If you start typing a book name, the box suggests matching books. Tap one to fill it in.
- For a Passage, pick the translation from the **Translation** menu next to the box, or type it at the end: \`Ps 23 BSB\`. Available: KJV, ASV, BSB, YLT, BBE. Without one, the default from the plugin settings is used.

## Several studies

Insert as many study boxes as you like; each works on its own. A box saves its reference into a small \`byble\` block in the note, which you'll see if you switch to source mode:

\`\`\`\`
\`\`\`byble
Jn 3:16
\`\`\`
\`\`\`\`

You can also write these blocks by hand. Put one reference per line to get one box per line.

## Updating the data

The plugin reads data files that are made from your Bybletoolz database on your Mac. If you rebuild the database, make the files again:

\`\`\`bash
cd ~/Code/Bybletoolz
.venv/bin/python obsidian-plugin/export.py "<vault>/.obsidian/plugins/bybletoolz/data"
\`\`\`

iCloud then syncs the new files to your phone and tablet.

## Troubleshooting

- **"Bybletoolz data not found":** the data files are missing from \`.obsidian/plugins/bybletoolz/data\`. Run the export command above, then reload Obsidian.
- **"Unknown book":** check the spelling, or use an abbreviation such as Gen, Exo, Matt.
- **"… has only N verses":** the verse number is past the end of that chapter.
- **"Word definitions aren't in the Bybletoolz data yet":** the data files were made before definitions were added. Run the export command above.
- **The book icon does nothing:** open a note and switch to editing mode first.
- **The guide is gone:** run **Bybletoolz: Open guide** to bring it back.
`;

/** Create the guide if it doesn't exist, then return it. Never overwrites. */
export async function ensureGuide(app: App, folder: string): Promise<TFile> {
  const dir = normalizePath(folder || "/");
  const path = normalizePath(dir === "/" ? GUIDE_NAME : `${dir}/${GUIDE_NAME}`);
  const existing = app.vault.getAbstractFileByPath(path);
  if (existing instanceof TFile) return existing;
  if (dir !== "/" && !app.vault.getAbstractFileByPath(dir)) {
    await app.vault.createFolder(dir);
  }
  return app.vault.create(path, GUIDE_MD);
}
