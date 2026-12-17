// The "Bybletoolz Guide" note the plugin puts in the vault.

import { App, normalizePath, TFile } from "obsidian";

export const GUIDE_NAME = "Bybletoolz Guide.md";

export const GUIDE_MD = `---
tags:
  - bybletoolz
---

Bybletoolz shows Bible passages and a verse-by-verse study guide from data stored inside this vault. It works offline on your computer, phone and tablet.

You can add your own notes to this page. The plugin won't overwrite it.

## Quick start

1. Open the study window in one of these ways:
   - tap the **book icon** in the ribbon (on a phone, it's in the side menu)
   - run **Bybletoolz: Study a reference** from the command palette
   - add that command to the mobile toolbar in *Settings → Mobile*
2. Type a reference, like \`Jn 3:16\`.
3. The line under the box shows what you'll get. Tap **Insert** to put it in your note at the cursor.

## One verse or many

| You type | You get |
|---|---|
| One verse: \`Jn 3:16\` | **Exeg**, the exegetical guide for that verse |
| A range: \`Rom 5:18-19\` | **Passage**, the verses in one translation |
| A chapter: \`Ps 23\` | **Passage**, the whole chapter |

Exeg works on a single verse. To study several verses closely, look them up one at a time.

## What Exeg shows

1. **Passage:** the KJV text, plus ASV, BSB, YLT and BBE wherever their wording differs.
2. **Original Language:** each Hebrew or Greek word with its Strong's number, transliteration, grammatical form and a short meaning.
3. **Cross-References:** related verses, with their KJV text.
4. **Translation Notes:** notes on phrases, figures of speech and context, from unfoldingWord (CC BY-SA 4.0).

Sections 2–4 start collapsed. Tap a heading to open it.

## Writing references

- Full names or abbreviations: \`John\`, \`Jn\`, \`Joh\`. Books with numbers work with or without a space: \`1 John\`, \`1Jn\`.
- A verse: \`Jn 3:16\`. A range: \`Rom 5:18-19\`. A whole chapter: \`Gen 1\`.
- Pick a translation for Passage by adding it at the end: \`Ps 23 BSB\`. Available: KJV, ASV, BSB, YLT, BBE. Without one, the default from the plugin settings is used.

## Live study blocks

Instead of inserting text, you can write a \`byble\` code block. It shows the study whenever you view the note, and stays small in the file:

\`\`\`\`
\`\`\`byble
Jn 3:16
\`\`\`
\`\`\`\`

Put several references in one block, one per line. Here is a live example:

\`\`\`byble
Ps 23:1-3
\`\`\`

In a live block, tap a cross-reference to open that verse's study in a pop-up.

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
