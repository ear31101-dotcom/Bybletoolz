import esbuild from "esbuild";
import { readdirSync, rmSync } from "fs";

const mode = process.argv[2];

if (mode === "test") {
  rmSync(".test-build", { recursive: true, force: true });
  // Bundle each test file for Node's built-in test runner.
  const entries = readdirSync("test").filter((f) => f.endsWith(".test.ts")).map((f) => `test/${f}`);
  await esbuild.build({
    entryPoints: entries,
    bundle: true,
    platform: "node",
    format: "cjs",
    outdir: ".test-build",
    outExtension: { ".js": ".cjs" },
    logLevel: "info",
  });
} else {
  const prod = mode === "production";
  const ctx = await esbuild.context({
    entryPoints: ["src/main.ts"],
    bundle: true,
    external: ["obsidian", "electron", "@codemirror/*", "@lezer/*"],
    format: "cjs",
    target: "es2018",
    logLevel: "info",
    sourcemap: prod ? false : "inline",
    treeShaking: true,
    outfile: "main.js",
  });
  if (prod) {
    await ctx.rebuild();
    process.exit(0);
  } else {
    await ctx.watch();
  }
}
