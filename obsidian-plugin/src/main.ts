import {
  App,
  Editor,
  MarkdownRenderChild,
  MarkdownRenderer,
  MarkdownView,
  Notice,
  Plugin,
  PluginSettingTab,
  Setting,
} from "obsidian";
import { BibleData } from "./data";
import { ensureGuide } from "./guide";
import { ResultModal, StudyModal } from "./modal";
import { Meta, ParseResult, RefParser } from "./ref";
import { studyMarkdown } from "./render";

interface Settings {
  defaultTranslation: string;
  guideFolder: string;
  guideCreated: boolean;
  lastRef: string;
  lastTranslation: string;
}

const DEFAULTS: Settings = {
  defaultTranslation: "KJV",
  guideFolder: "",
  guideCreated: false,
  lastRef: "",
  lastTranslation: "",
};

export default class BybletoolzPlugin extends Plugin {
  settings: Settings = { ...DEFAULTS };
  data!: BibleData;
  meta: Meta | null = null;
  parser: RefParser | null = null;
  loadError = "";

  async onload() {
    await this.loadSettings();

    const dataDir = `${this.manifest.dir}/data`;
    this.data = new BibleData((p) => this.app.vault.adapter.readBinary(p), dataDir);
    try {
      this.meta = await this.data.loadMeta();
      this.parser = new RefParser(this.meta);
    } catch (e) {
      this.loadError = (await this.app.vault.adapter.exists(`${dataDir}/meta.json`))
        ? (e as Error).message
        : `Bybletoolz data not found in ${dataDir}. Run obsidian-plugin/export.py — see the Bybletoolz Guide.`;
      new Notice(this.loadError, 10000);
    }

    this.addRibbonIcon("book-open", "Bybletoolz: Study a reference", () => this.openStudy());

    this.addCommand({
      id: "study-reference",
      name: "Study a reference",
      icon: "book-open",
      callback: () => this.openStudy(),
    });

    this.addCommand({
      id: "open-guide",
      name: "Open guide",
      icon: "help-circle",
      callback: () => void this.openGuide(),
    });

    this.registerMarkdownCodeBlockProcessor("byble", (source, el, ctx) => {
      const child = new MarkdownRenderChild(el);
      ctx.addChild(child);
      void this.renderBlock(source, el, ctx.sourcePath, child);
    });

    this.addSettingTab(new BybletoolzSettingTab(this.app, this));

    // Create the guide once, after the vault is ready. Never overwrite it.
    this.app.workspace.onLayoutReady(async () => {
      if (this.settings.guideCreated) return;
      try {
        await ensureGuide(this.app, this.settings.guideFolder);
        this.settings.guideCreated = true;
        await this.saveSettings();
      } catch (e) {
        console.error("Bybletoolz: could not create the guide", e);
      }
    });
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULTS, await this.loadData());
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  /** Markdown for a parsed reference (single verse → Exeg, else Passage). */
  async markdownFor(r: Extract<ParseResult, { ok: true }>, translation?: string): Promise<string> {
    if (!this.meta) throw new Error(this.loadError || "Bybletoolz data isn't loaded.");
    return studyMarkdown(
      this.data,
      this.meta,
      r.ref,
      r.mode,
      r.label,
      r.ref.translation ?? translation ?? this.settings.defaultTranslation,
    );
  }

  private activeEditor(): Editor | null {
    return this.app.workspace.getActiveViewOfType(MarkdownView)?.editor ?? null;
  }

  openStudy(initial?: string) {
    const editor = this.activeEditor();
    new StudyModal(this.app, this, initial ?? this.settings.lastRef, !!editor, (md, label) => {
      const ed = this.activeEditor();
      if (ed) {
        const cur = ed.getCursor();
        const before = cur.ch > 0 ? "\n\n" : "";
        ed.replaceRange(`${before}${md}\n`, cur);
      } else {
        this.showResult(label, md, "");
      }
    }).open();
  }

  showResult(title: string, md: string, sourcePath: string) {
    new ResultModal(this.app, title, md, sourcePath, (el) => this.linkCrossRefs(el, sourcePath)).open();
  }

  async openGuide() {
    try {
      const file = await ensureGuide(this.app, this.settings.guideFolder);
      this.settings.guideCreated = true;
      await this.saveSettings();
      await this.app.workspace.getLeaf(false).openFile(file);
    } catch (e) {
      new Notice(`Bybletoolz: could not open the guide. ${(e as Error).message}`);
    }
  }

  private async renderBlock(source: string, el: HTMLElement, sourcePath: string, child: MarkdownRenderChild) {
    el.addClass("byble-output");
    const lines = source.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!lines.length) {
      el.createDiv({ cls: "byble-error", text: "Empty byble block. Add a reference, e.g. Jn 3:16." });
      return;
    }
    if (!this.parser) {
      el.createDiv({ cls: "byble-error", text: this.loadError });
      return;
    }
    for (const line of lines) {
      const r = this.parser.parse(line);
      const part = el.createDiv("byble-part");
      if (!r.ok) {
        part.createDiv({ cls: "byble-error", text: `${line}: ${r.error}` });
        continue;
      }
      try {
        const md = await this.markdownFor(r);
        await MarkdownRenderer.render(this.app, md, part, sourcePath, child);
        this.linkCrossRefs(part, sourcePath);
      } catch (e) {
        part.createDiv({ cls: "byble-error", text: `${line}: ${(e as Error).message}` });
      }
    }
  }

  /** Make cross-reference labels tappable: open that verse's study in a pop-up. */
  private linkCrossRefs(el: HTMLElement, sourcePath: string) {
    if (!this.parser) return;
    el.querySelectorAll<HTMLElement>('.callout[data-callout="example"] li > strong:first-child').forEach((strong) => {
      const label = strong.textContent ?? "";
      const r = this.parser!.parse(label);
      if (!r.ok) return;
      strong.addClass("byble-xref");
      strong.setAttr("role", "button");
      strong.addEventListener("click", async (e) => {
        e.preventDefault();
        e.stopPropagation();
        try {
          this.showResult(r.label, await this.markdownFor(r), sourcePath);
        } catch (err) {
          new Notice((err as Error).message);
        }
      });
    });
  }
}

class BybletoolzSettingTab extends PluginSettingTab {
  constructor(app: App, private plugin: BybletoolzPlugin) {
    super(app, plugin);
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();

    const meta = this.plugin.meta;
    new Setting(containerEl)
      .setName("Data")
      .setDesc(
        meta
          ? `Loaded: ${meta.books.length} books, ${meta.translations.join(", ")}. Exported ${meta.generated.slice(0, 10)}.`
          : this.plugin.loadError,
      );

    new Setting(containerEl)
      .setName("Default translation")
      .setDesc("Used for Passage when you don't name a translation.")
      .addDropdown((d) => {
        for (const t of meta?.translations ?? ["KJV", "ASV", "BSB", "YLT", "BBE"]) d.addOption(t, t);
        d.setValue(this.plugin.settings.defaultTranslation).onChange(async (v) => {
          this.plugin.settings.defaultTranslation = v;
          this.plugin.settings.lastTranslation = "";
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Guide folder")
      .setDesc("Where the Bybletoolz Guide note lives. Leave blank for the top of the vault.")
      .addText((t) =>
        t
          .setPlaceholder("e.g. Bible Study Resources")
          .setValue(this.plugin.settings.guideFolder)
          .onChange(async (v) => {
            this.plugin.settings.guideFolder = v.trim();
            await this.plugin.saveSettings();
          }),
      );

    new Setting(containerEl)
      .setName("Open guide")
      .setDesc("Opens the guide, or creates it again if it was deleted.")
      .addButton((b) => b.setButtonText("Open").onClick(() => void this.plugin.openGuide()));
  }
}
