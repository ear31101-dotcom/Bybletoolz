// The live study block: a reference box inside the note, with the result
// underneath that updates as you type (like the Thermo Interpolator).
//
//   ```byble
//   Jn 3:16
//   ```
//
// One verse gives Exeg; a range or a whole chapter gives Passage. What you
// type is saved back into the block, so the note shows the same study next time.

import {
  App,
  Component,
  MarkdownPostProcessorContext,
  MarkdownRenderChild,
  MarkdownRenderer,
  MarkdownView,
  TFile,
} from "obsidian";
import { findBlock, lineEdit, setBlockLine } from "./blockedit";
import type { Word } from "./data";
import { strongsSegments } from "./lexicon";
import type BybletoolzPlugin from "./main";
import type { ParseResult } from "./ref";

const RENDER_DELAY_MS = 350;

/** A word in the definition panel: its Strong's number, and its row in the verse (-1 if reached from a root). */
interface Shown {
  number: string;
  index: number;
}
const TRANSLATION_TOKEN = /\s+([A-Za-z]{3})\s*$/;

export class StudyBlock extends MarkdownRenderChild {
  private app: App;
  private text: string;
  private saved: string;
  private translation: string;
  private result: ParseResult | null = null;

  private inputEl!: HTMLInputElement;
  private transWrap!: HTMLElement;
  private transEl!: HTMLSelectElement;
  private statusEl!: HTMLElement;
  private suggestEl!: HTMLElement;
  private outEl!: HTMLElement;
  private outComponent: Component | null = null;
  private timer: number | null = null;
  private renderToken = 0;

  // Word-definition panel (Exeg's Original Language table)
  private wordPanel: HTMLElement | null = null;
  private wordRows = new Map<number, HTMLElement>(); // word index in the verse → table row
  private words: Word[] = [];
  private wordHistory: Shown[] = []; // words shown before, for Back
  private wordShown: Shown | null = null;
  private wordToken = 0;

  constructor(
    containerEl: HTMLElement,
    private plugin: BybletoolzPlugin,
    private ctx: MarkdownPostProcessorContext,
    private blockEl: HTMLElement,
    private source: string, // the block's whole content, used to find it in the note
    initial: string,
    private lineOffset: number, // which content line of the block this box owns
  ) {
    super(containerEl);
    this.app = plugin.app;
    this.text = initial;
    this.saved = initial;
    this.translation = plugin.settings.defaultTranslation;
  }

  onload() {
    const root = this.containerEl;
    root.addClass("byble-box");

    const form = root.createDiv("byble-form");

    const refField = form.createDiv("byble-field byble-field-ref");
    refField.createSpan({ text: "Reference" });
    this.inputEl = refField.createEl("input", {
      type: "text",
      cls: "byble-input",
      attr: {
        placeholder: "Jn 3:16 · Jn 3:16-17 · Jn 3",
        autocapitalize: "words",
        autocomplete: "off",
        spellcheck: "false",
        enterkeyhint: "done",
      },
    });
    this.inputEl.value = this.text;
    this.inputEl.addEventListener("input", () => {
      this.text = this.inputEl.value;
      this.update();
    });
    // In editing view Obsidian's editor takes the Enter keydown before the box
    // sees it, so save on the key's release and on the field's own change event.
    this.inputEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter") e.preventDefault();
    });
    this.inputEl.addEventListener("keyup", (e) => {
      if (e.key === "Enter") void this.save();
    });
    this.inputEl.addEventListener("change", () => void this.save());
    this.inputEl.addEventListener("blur", () => void this.save());

    this.transWrap = form.createDiv("byble-field");
    this.transWrap.createSpan({ text: "Translation" });
    this.transEl = this.transWrap.createEl("select");
    for (const t of this.plugin.meta?.translations ?? []) this.transEl.createEl("option", { text: t, value: t });
    this.transEl.addEventListener("change", () => {
      this.translation = this.transEl.value;
      this.setTranslationToken(this.translation);
      this.update(true);
      void this.save();
    });

    this.statusEl = root.createDiv("byble-status");
    this.suggestEl = root.createDiv("byble-suggest");
    this.outEl = root.createDiv("byble-out");

    this.update(true);
  }

  onunload() {
    if (this.timer !== null) window.clearTimeout(this.timer);
    this.outComponent?.unload();
  }

  /** Re-read the reference, show the mode, and (after a pause) the result. */
  private update(immediate = false) {
    const parser = this.plugin.parser;
    this.suggestEl.empty();

    if (!parser) {
      this.setStatus(this.plugin.loadError || "Bybletoolz data isn't loaded.", "is-error");
      this.transWrap.hide();
      return;
    }

    const r = (this.result = this.text.trim() ? parser.parse(this.text) : null);
    let passage = false;

    if (!r) {
      this.setStatus("Type a reference. One verse gives Exeg; a range or chapter gives Passage.", "");
    } else if (r.ok) {
      if (r.mode === "exeg") {
        this.setStatus(`${r.label} → Exeg`, "is-ok");
      } else {
        passage = true;
        this.translation = r.ref.translation ?? this.plugin.settings.defaultTranslation;
        const n = `${r.verseCount} verse${r.verseCount === 1 ? "" : "s"}`;
        this.setStatus(`${r.label} · ${n} → Passage`, "is-ok");
      }
    } else {
      this.setStatus(r.error, "is-error");
      for (const name of r.suggestions) {
        const chip = this.suggestEl.createEl("button", { text: name, cls: "byble-chip" });
        chip.addEventListener("mousedown", (e) => e.preventDefault()); // keep focus in the box
        chip.addEventListener("click", () => {
          const tail = this.text.replace(/^\s*(\d\s*)?[A-Za-z. ]*?(?=\s*\d|$)/, "").trim();
          this.text = `${name} ${tail}`;
          this.inputEl.value = this.text;
          this.inputEl.focus();
          this.update();
        });
      }
    }

    this.transWrap.toggle(passage);
    this.transEl.value = this.translation;

    if (this.timer !== null) window.clearTimeout(this.timer);
    if (!r?.ok) {
      this.clearOutput();
      return;
    }
    if (immediate) void this.renderResult();
    else this.timer = window.setTimeout(() => void this.renderResult(), RENDER_DELAY_MS);
  }

  private setStatus(text: string, cls: string) {
    this.statusEl.setText(text);
    this.statusEl.className = `byble-status ${cls}`.trim();
  }

  private clearOutput() {
    this.renderToken++;
    this.outComponent?.unload();
    this.outComponent = null;
    this.outEl.empty();
  }

  private async renderResult() {
    const r = this.result;
    if (!r?.ok) return;
    const token = ++this.renderToken;
    let md: string;
    try {
      md = await this.plugin.markdownFor(r, this.translation);
    } catch (e) {
      if (token === this.renderToken) this.setStatus((e as Error).message, "is-error");
      return;
    }
    if (token !== this.renderToken) return; // a newer reference was typed meanwhile

    this.outComponent?.unload();
    this.outComponent = new Component();
    this.outComponent.load();
    this.outEl.empty();
    await MarkdownRenderer.render(this.app, md, this.outEl, this.ctx.sourcePath, this.outComponent);
    this.linkCrossRefs();
    if (r.mode === "exeg") await this.linkWords(token);
  }

  /** Tapping a Greek or Hebrew word (or its Strong's number) shows its full definition. */
  private async linkWords(token: number) {
    const r = this.result;
    this.wordPanel = null;
    this.wordRows = new Map();
    this.wordShown = null;
    this.wordHistory = [];
    if (!r?.ok) return;
    const v = await this.plugin.data.verse(r.ref.book, r.ref.chapter, r.ref.start);
    if (token !== this.renderToken || !v) return;
    this.words = v.w;

    const callout = this.outEl.querySelector<HTMLElement>('.callout[data-callout="info"]');
    const table = callout?.querySelector("table");
    if (!callout || !table) return;
    const rows = Array.from(table.querySelectorAll<HTMLElement>("tbody tr"));
    if (rows.length !== this.words.length) return; // table doesn't line up with the data

    rows.forEach((row, i) => {
      const number = this.words[i][1];
      if (!number) return;
      this.wordRows.set(i, row);
      // column 2 is the Strong's number, column 3 the original word
      for (const cell of [row.children[1], row.children[2]] as HTMLElement[]) {
        if (!cell) continue;
        cell.addClass("byble-word");
        cell.setAttr("role", "button");
        cell.setAttr("tabindex", "0");
        cell.setAttr("aria-label", `Definition of ${number}`);
        const open = (e: Event) => {
          e.preventDefault();
          e.stopPropagation();
          if (this.wordShown?.index === i && !this.wordHistory.length) this.closeWord();
          else void this.showWord(number, i, true);
        };
        cell.addEventListener("click", open);
        cell.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") open(e);
        });
      }
    });

    // The panel sits under the table, inside the (foldable) callout
    const content = callout.querySelector<HTMLElement>(".callout-content") ?? callout;
    this.wordPanel = content.createDiv("byble-lex");
    this.wordPanel.hide();
  }

  /**
   * Show a word's lexicon entry in the panel.
   * `index` is the word's row in this verse (for its form here), or -1 for a
   * word reached from another entry's root. `fresh` starts a new history.
   */
  private async showWord(number: string, index: number, fresh: boolean) {
    const panel = this.wordPanel;
    if (!panel) return;
    if (fresh) this.wordHistory = [];
    else if (this.wordShown) this.wordHistory.push(this.wordShown);
    this.wordShown = { number, index };
    const token = ++this.wordToken;

    const selected = index >= 0 ? this.wordRows.get(index) : undefined;
    for (const row of this.wordRows.values()) row.toggleClass("is-selected", row === selected);

    let entry;
    try {
      entry = await this.plugin.data.lexEntry(number);
    } catch (e) {
      if (token !== this.wordToken) return;
      panel.empty();
      panel.show();
      panel.createDiv({ cls: "byble-lex-error", text: (e as Error).message });
      return;
    }
    // Strong's numbers in the root that have an entry of their own can be tapped
    // (a few roots name numbers that aren't in the lexicon)
    const rootSegs = strongsSegments(entry?.root ?? "");
    const linkable = new Set<string>();
    for (const seg of rootSegs) {
      if (!seg.number || seg.number === number || linkable.has(seg.number)) continue;
      try {
        if (await this.plugin.data.lexEntry(seg.number)) linkable.add(seg.number);
      } catch {
        // leave it as plain text
      }
    }
    if (token !== this.wordToken) return; // another word was tapped meanwhile

    panel.empty();
    panel.show();

    const head = panel.createDiv("byble-lex-head");
    const title = head.createDiv("byble-lex-title");
    title.createSpan({ cls: "byble-lex-num", text: number });
    if (entry) {
      title.createSpan({ cls: "byble-lex-word", text: entry.word, attr: { lang: entry.language === "Hebrew" ? "he" : "grc" } });
      if (entry.transliteration) title.createSpan({ cls: "byble-lex-translit", text: entry.transliteration });
      if (entry.pronunciation) title.createSpan({ cls: "byble-lex-pron", text: `(${entry.pronunciation})` });
      title.createSpan({ cls: "byble-lex-lang", text: entry.language });
    }
    const buttons = head.createDiv("byble-lex-buttons");
    if (this.wordHistory.length) {
      const back = buttons.createEl("button", { cls: "byble-lex-btn", text: "← Back", attr: { "aria-label": "Back" } });
      back.addEventListener("click", (e) => {
        e.preventDefault();
        const prev = this.wordHistory.pop();
        if (!prev) return;
        this.wordShown = null; // don't push the current word again
        void this.showWord(prev.number, prev.index, false);
      });
    }
    const close = buttons.createEl("button", { cls: "byble-lex-btn", text: "✕", attr: { "aria-label": "Close definition" } });
    close.addEventListener("click", (e) => {
      e.preventDefault();
      this.closeWord();
    });

    if (!entry) {
      panel.createDiv({ cls: "byble-lex-empty", text: `No lexicon entry for ${number}.` });
      return;
    }

    const facts = panel.createDiv("byble-lex-facts");
    const fact = (label: string, fill: (el: HTMLElement) => void) => {
      const line = facts.createDiv("byble-lex-fact");
      line.createSpan({ cls: "byble-lex-label", text: label });
      fill(line.createSpan());
    };
    const form = index >= 0 ? this.words[index]?.[4] : "";
    if (form) fact("Form here", (el) => el.setText(form));
    if (entry.gloss) fact("Gloss", (el) => el.setText(entry.gloss));
    if (entry.root) {
      fact("Root", (el) => {
        for (const seg of rootSegs) {
          if (!seg.number || !linkable.has(seg.number)) {
            el.appendText(seg.text);
            continue;
          }
          const link = el.createSpan({ cls: "byble-lex-link", text: seg.text, attr: { role: "button", tabindex: "0" } });
          const go = (e: Event) => {
            e.preventDefault();
            e.stopPropagation();
            void this.showWord(seg.number!, -1, false);
          };
          link.addEventListener("click", go);
          link.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") go(e);
          });
        }
      });
    }

    if (entry.definition) {
      const def = panel.createDiv("byble-lex-def");
      for (const line of entry.definition.split("\n")) def.createDiv({ text: line });
    }
    panel.scrollIntoView({ block: "nearest" });
  }

  private closeWord() {
    this.wordToken++;
    this.wordShown = null;
    this.wordHistory = [];
    for (const row of this.wordRows.values()) row.removeClass("is-selected");
    if (this.wordPanel) {
      this.wordPanel.empty();
      this.wordPanel.hide();
    }
  }

  /** Tapping a cross-reference opens that verse in this same box. */
  private linkCrossRefs() {
    const parser = this.plugin.parser;
    if (!parser) return;
    this.outEl
      .querySelectorAll<HTMLElement>('.callout[data-callout="example"] li > strong:first-child')
      .forEach((strong) => {
        const label = strong.textContent ?? "";
        if (!parser.parse(label).ok) return;
        strong.addClass("byble-xref");
        strong.setAttr("role", "button");
        strong.addEventListener("click", (e) => {
          e.preventDefault();
          e.stopPropagation();
          this.text = label;
          this.inputEl.value = label;
          this.update(true);
          void this.save();
          this.containerEl.scrollIntoView({ block: "nearest" });
        });
      });
  }

  /** Put the chosen translation at the end of the reference text. */
  private setTranslationToken(t: string) {
    let base = this.text.trim();
    const m = base.match(TRANSLATION_TOKEN);
    if (m && this.plugin.meta?.translations.includes(m[1].toUpperCase())) {
      base = base.slice(0, m.index).trim();
    }
    this.text = t === this.plugin.settings.defaultTranslation ? base : `${base} ${t}`;
    this.inputEl.value = this.text;
  }

  /** Write the reference back into the note, so it's there next time. */
  private async save() {
    const value = this.text.trim();
    if (value === this.saved.trim()) return;

    const file = this.app.vault.getAbstractFileByPath(this.ctx.sourcePath);
    if (!(file instanceof TFile)) return; // e.g. shown in a hover preview
    // Obsidian reports where the block is in reading view; in editing view
    // it often doesn't, so the block is also found by its contents.
    const hint = this.ctx.getSectionInfo(this.blockEl)?.lineStart;

    // If the note is open in an editor, change it there, so the edit merges
    // with anything typed in the note and can be undone.
    const view = this.app.workspace
      .getLeavesOfType("markdown")
      .map((l) => l.view)
      .find((v): v is MarkdownView => v instanceof MarkdownView && v.file?.path === file.path);

    let done = false;
    if (view) {
      const ed = view.editor;
      const span = findBlock(ed.getValue().split("\n"), this.source, hint);
      if (span) {
        const { line, insert } = lineEdit(span, this.lineOffset, value);
        if (insert) ed.replaceRange(`${value}\n`, { line, ch: 0 });
        else ed.setLine(line, value);
        done = true;
      }
    } else {
      await this.app.vault.process(file, (data) => {
        const next = setBlockLine(data, this.source, this.lineOffset, value, hint);
        done = next !== null;
        return next ?? data;
      });
    }
    if (!done) return;

    // Keep our copy of the block in step, for the next save before a re-render
    const lines = this.source.split("\n");
    if (this.lineOffset < lines.length) lines[this.lineOffset] = value;
    else lines.push(value);
    this.source = lines.join("\n");
    this.saved = value;
  }
}

/** Render a `byble` block: one study box per reference line (an empty block gives one empty box). */
export function renderStudyBlock(
  plugin: BybletoolzPlugin,
  source: string,
  el: HTMLElement,
  ctx: MarkdownPostProcessorContext,
) {
  el.addClass("byble-block");
  const lines = source.split("\n");
  let made = 0;
  lines.forEach((line, i) => {
    if (!line.trim()) return;
    ctx.addChild(new StudyBlock(el.createDiv(), plugin, ctx, el, source, line.trim(), i));
    made++;
  });
  if (!made) ctx.addChild(new StudyBlock(el.createDiv(), plugin, ctx, el, source, "", 0));
}
