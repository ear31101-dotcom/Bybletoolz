// The study window: one reference box with a live preview of what you'll get.

import { App, Component, MarkdownRenderer, Modal, Setting } from "obsidian";
import type BybletoolzPlugin from "./main";
import type { ParseResult } from "./ref";

export class StudyModal extends Modal {
  private input = "";
  private result: ParseResult | null = null;
  private translation: string;
  private statusEl!: HTMLElement;
  private suggestEl!: HTMLElement;
  private translationSetting!: Setting;
  private textEl!: HTMLInputElement;
  private submitBtn!: HTMLButtonElement;

  constructor(
    app: App,
    private plugin: BybletoolzPlugin,
    initial: string,
    private canInsert: boolean,
    private onSubmit: (markdown: string, ref: string) => void,
  ) {
    super(app);
    this.input = initial;
    this.translation = plugin.settings.lastTranslation || plugin.settings.defaultTranslation;
  }

  onOpen() {
    const { contentEl } = this;
    this.titleEl.setText("Study a reference");
    contentEl.addClass("byble-modal");

    const box = contentEl.createDiv("byble-input-row");
    this.textEl = box.createEl("input", {
      type: "text",
      cls: "byble-input",
      attr: {
        placeholder: "Jn 3:16  ·  Rom 5:18-19  ·  Ps 23",
        autocapitalize: "words",
        autocomplete: "off",
        spellcheck: "false",
      },
    });
    this.textEl.value = this.input;
    this.textEl.addEventListener("input", () => {
      this.input = this.textEl.value;
      this.update();
    });
    this.textEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        void this.submit();
      }
    });

    this.statusEl = contentEl.createDiv("byble-status");
    this.suggestEl = contentEl.createDiv("byble-suggest");

    this.translationSetting = new Setting(contentEl).setName("Translation").addDropdown((d) => {
      for (const t of this.plugin.meta?.translations ?? []) d.addOption(t, t);
      d.setValue(this.translation).onChange((v) => (this.translation = v));
    });

    new Setting(contentEl)
      .addButton((b) => b.setButtonText("Cancel").onClick(() => this.close()))
      .addButton((b) => {
        this.submitBtn = b.buttonEl;
        b.setButtonText(this.canInsert ? "Insert" : "Show")
          .setCta()
          .onClick(() => void this.submit());
      });

    this.update();
    window.setTimeout(() => {
      this.textEl.focus();
      this.textEl.select();
    }, 50);
  }

  private update() {
    const parser = this.plugin.parser;
    this.suggestEl.empty();
    if (!parser) {
      this.statusEl.setText("Bybletoolz data isn't loaded. See the Bybletoolz Guide.");
      this.statusEl.className = "byble-status is-error";
      this.submitBtn.disabled = true;
      return;
    }

    const r = (this.result = this.input.trim() ? parser.parse(this.input) : null);
    let showTranslation = false;

    if (!r) {
      this.statusEl.setText("One verse gives Exeg. More than one gives Passage.");
      this.statusEl.className = "byble-status";
    } else if (r.ok) {
      if (r.mode === "exeg") {
        this.statusEl.setText(`${r.label} → Exeg`);
      } else {
        const n = `${r.verseCount} verse${r.verseCount === 1 ? "" : "s"}`;
        this.statusEl.setText(`${r.label} · ${n} → Passage`);
        showTranslation = true;
        if (r.ref.translation) {
          this.translation = r.ref.translation;
          (this.translationSetting.controlEl.querySelector("select") as HTMLSelectElement).value =
            r.ref.translation;
        }
      }
      this.statusEl.className = "byble-status is-ok";
    } else {
      this.statusEl.setText(r.error);
      this.statusEl.className = "byble-status is-error";
      for (const name of r.suggestions) {
        const chip = this.suggestEl.createEl("button", { text: name, cls: "byble-chip" });
        chip.addEventListener("click", () => {
          // Replace the book part, keep whatever chapter/verse follows it
          const tail = this.input.replace(/^\s*(\d\s*)?[A-Za-z. ]*?(?=\s*\d|$)/, "").trim();
          this.input = `${name} ${tail}`;
          this.textEl.value = this.input;
          this.textEl.focus();
          this.update();
        });
      }
    }

    this.translationSetting.settingEl.toggle(showTranslation);
    this.submitBtn.disabled = !r?.ok;
  }

  private async submit() {
    const r = this.result;
    if (!r?.ok) return;
    this.submitBtn.disabled = true;
    try {
      const md = await this.plugin.markdownFor(r, this.translation);
      this.plugin.settings.lastRef = this.input.trim();
      if (r.mode === "passage") this.plugin.settings.lastTranslation = this.translation;
      await this.plugin.saveSettings();
      this.close();
      this.onSubmit(md, r.label);
    } catch (e) {
      this.statusEl.setText((e as Error).message);
      this.statusEl.className = "byble-status is-error";
      this.submitBtn.disabled = false;
    }
  }

  onClose() {
    this.contentEl.empty();
  }
}

/** A pop-up that shows rendered study Markdown (used for "Show" and cross-ref taps). */
export class ResultModal extends Modal {
  private component = new Component();

  constructor(
    app: App,
    private titleText: string,
    private markdown: string,
    private sourcePath: string,
    private afterRender?: (el: HTMLElement) => void,
  ) {
    super(app);
  }

  async onOpen() {
    this.titleEl.setText(this.titleText);
    this.modalEl.addClass("byble-result-modal");
    this.component.load();
    const body = this.contentEl.createDiv("byble-output markdown-rendered");
    await MarkdownRenderer.render(this.app, this.markdown, body, this.sourcePath, this.component);
    this.afterRender?.(body);
  }

  onClose() {
    this.component.unload();
    this.contentEl.empty();
  }
}
