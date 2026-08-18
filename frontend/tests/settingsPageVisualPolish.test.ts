import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const page = readFileSync(new URL("../src/pages/SettingsPage.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("settings page groups Agent mode controls as an accessible compact radio group", () => {
  assert.match(page, /className="detail-fact-grid settings-mode-grid"/);
  assert.match(page, /role="radiogroup"/);
  assert.match(page, /aria-label="Agent 优化模式"/);
  assert.match(styles, /\.settings-page \.settings-mode-grid input\[type="radio"\][\s\S]*width: 18px/);
  assert.match(styles, /\.settings-page \.settings-mode-grid \.advisor-change:has\(input:checked\)/);
});

test("settings connection form uses stable responsive grids and compact state controls", () => {
  assert.match(page, /className="detail-fact-grid settings-connection-grid"/);
  assert.match(styles, /\.settings-page \.settings-connection-grid \{[\s\S]*repeat\(4/);
  assert.match(styles, /@media \(max-width: 980px\)[\s\S]*repeat\(2/);
  assert.match(styles, /@media \(max-width: 700px\)[\s\S]*grid-template-columns: 1fr/);
  assert.match(styles, /\.settings-page \.settings-connection-grid input\[type="checkbox"\][\s\S]*height: 18px/);
});

test("settings page keeps one restrained panel and typography system", () => {
  assert.match(styles, /\.settings-page \.studio-panel \{[\s\S]*box-shadow: 0 2px 10px/);
  assert.match(styles, /\.settings-page \.studio-section-heading h2 \{[\s\S]*font-size: 20px/);
  assert.match(styles, /\.settings-page \.studio-page-header h1 \{[\s\S]*clamp\(30px/);
  assert.match(styles, /\.settings-page \.studio-actions \{[\s\S]*justify-content: flex-end/);
});
