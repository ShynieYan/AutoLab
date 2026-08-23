import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const page = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("experiment center provides clear copy for all four status views", () => {
  assert.match(page, /title: "实验中心"/);
  assert.match(page, /title: "运行中的实验"/);
  assert.match(page, /title: "已完成实验"/);
  assert.match(page, /title: "失败实验"/);
  assert.match(page, /history-view-\$\{view\.key\}/);
});

test("history rows retain routes and expose scan-friendly semantic cells", () => {
  assert.match(page, /data-label="实验" className="history-experiment-cell"/);
  assert.match(page, /data-label="最佳结果" className="history-result-cell"/);
  assert.match(page, /data-label="创建时间" className="history-time-cell"/);
  assert.match(page, /item\.status\.toLowerCase\(\) === "failed" \? "audit" : "results"/);
  assert.doesNotMatch(page, /<th>控制方式<\/th>/);
  assert.doesNotMatch(page, /aria-label="控制方式筛选"/);
});

test("history table uses restrained status accents and tabular numeric values", () => {
  assert.match(styles, /\.history-view-badge\.running/);
  assert.match(styles, /\.history-view-badge\.completed/);
  assert.match(styles, /\.history-view-badge\.failed/);
  assert.match(styles, /\.history-result-cell,[\s\S]*font-variant-numeric: tabular-nums/);
  assert.match(styles, /\.history-result-cell \.numeric-cell \{[\s\S]*text-align: left;/);
  assert.match(styles, /\.history-experiment-table \.history-row\.failed > td:first-child/);
});

test("desktop history rows keep long names wrapped and every field in one aligned table row", () => {
  assert.match(page, /<colgroup>/);
  assert.match(page, /history-col-experiment/);
  assert.match(page, /className="history-dataset-cell"[^>]*><span>/);
  assert.match(page, /<tr key=\{item\.run_id\}[\s\S]*?<\/tr>/);
  assert.match(styles, /\.history-col-experiment \{ width: 270px; \}/);
  assert.match(styles, /\.history-experiment-cell strong \{[\s\S]*white-space: normal;[\s\S]*-webkit-line-clamp: 2;/);
  assert.match(styles, /\.history-dataset-cell > span \{[\s\S]*white-space: normal;[\s\S]*-webkit-line-clamp: 2;/);
  assert.match(styles, /\.history-experiment-table tbody tr \{[\s\S]*border-bottom: 1px solid/);
  assert.match(styles, /\.studio-table-card\.history-experiment-table th,[\s\S]*\.studio-table-card\.history-experiment-table td \{[\s\S]*border-bottom: 0;[\s\S]*vertical-align: middle;/);
});

test("history filters and experiment rows adapt without horizontal overflow on small screens", () => {
  assert.match(styles, /@media \(max-width: 760px\)[\s\S]*\.history-filter-bar \{[\s\S]*grid-template-columns: 1fr/);
  assert.match(styles, /\.history-experiment-table \.history-row \{[\s\S]*grid-template-columns: minmax\(0, 1fr\) auto/);
  assert.match(styles, /\.history-experiment-table \.history-row > td \{[\s\S]*grid-column: 1 \/ -1/);
  assert.match(styles, /content: attr\(data-label\)/);
});

test("实验对比先展示中文可比性结论再展示结果与设置差异", () => {
  assert.match(page, /comparisonPresentation\(comparison\)/);
  assert.match(page, /影响直接比较的原因/);
  assert.match(page, /B − A 主指标差值/);
  assert.match(page, /实验设置差异/);
  assert.match(styles, /\.comparison-checks \{ display:grid;/);
  assert.match(styles, /\.comparison-result-grid \{ display:grid;/);
  assert.match(styles, /\.comparison-design table \{ width:100%; table-layout:fixed;/);
});
