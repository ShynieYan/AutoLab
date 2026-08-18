import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const home = readFileSync(new URL("../src/pages/HomePage.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("home entry keeps one explicit accessible primary task", () => {
  assert.match(home, /aria-label="新建结构化表格自动优化任务"/);
  assert.match(home, /workflowStore\.reset\(\); navigate\(structuredTableProductEntry\.destination\)/);
  assert.match(home, /className="home-entry-action"/);
  assert.match(home, /开始配置实验/);
});

test("home entry uses a compact responsive engineering-console card", () => {
  assert.match(styles, /\.studio-home \.studio-entry-card \{[\s\S]*min-height: 280px/);
  assert.match(styles, /\.studio-home-grid\.single-entry-grid \{[\s\S]*width: min\(680px/);
  assert.match(styles, /\.studio-entry-footer \{[\s\S]*justify-content: space-between/);
  assert.match(styles, /@media \(max-width: 640px\)[\s\S]*\.studio-entry-footer \{[\s\S]*flex-direction: column/);
});
