import { App, Editor, Notice, Plugin, PluginSettingTab, Setting } from "obsidian";
import { renderStudyBlock } from "./block";
import { BibleData } from "./data";
import { ensureGuide } from "./guide";
import { Meta, ParseResult, RefParser } from "./ref";
import { studyMarkdown } from "./render";

interface Settings {
  defaultTranslation: string;
  guideFolder: string;
  guideCreated: boolean;
}

const DEFAULTS: Settings = {
  defaultTranslation: "KJV",
  guideFolder: "",
  guideCreated: false,
};

const EMPTY_BLOCK = "```byble\n\n```\n";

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

    // Like "Insert property interpolator": drop an empty study box at the cursor.
    this.addCommand({
      id: "insert-study",
      name: "Insert study",
      icon: "book-open",
      editorCallback: (editor) => this.insertStudy(editor),
    });

    this.addRibbonIcon("book-open", "Bybletoolz: Insert study", () => {
      const editor = this.app.workspace.activeEditor?.editor;
      if (editor) this.insertStudy(editor);
      else new Notice("Open a note in editing mode, then tap the book icon to add a study.");
    });

    this.addCommand({
      id: "open-guide",
      name: "Open guide",
      icon: "help-circle",
      callback: () => void this.openGuide(),
    });

    this.registerMarkdownCodeBlockProcessor("byble", (source, el, ctx) =>
      renderStudyBlock(this, source, el, ctx),
    );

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
    const saved = (await this.loadData()) ?? {};
    this.settings = {
      defaultTranslation: saved.defaultTranslation ?? DEFAULTS.defaultTranslation,
      guideFolder: saved.guideFolder ?? DEFAULTS.guideFolder,
      guideCreated: saved.guideCreated ?? DEFAULTS.guideCreated,
    };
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

  /** Put an empty study block on its own lines at the cursor. */
  insertStudy(editor: Editor) {
    const cur = editor.getCursor();
    const before = editor.getLine(cur.line).trim() ? "\n\n" : "";
    if (before) editor.setCursor({ line: cur.line, ch: editor.getLine(cur.line).length });
    editor.replaceSelection(`${before}${EMPTY_BLOCK}`);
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
