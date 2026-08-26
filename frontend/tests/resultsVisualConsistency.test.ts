import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const page = readFileSync(
  new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url),
  "utf8",
);
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");
const evaluation = readFileSync(
  new URL("../src/components/results/ModelEvaluationPanel.tsx", import.meta.url),
  "utf8",
);
const overview = readFileSync(new URL("../src/components/results/ResultOverview.tsx", import.meta.url), "utf8");
const comparison = readFileSync(new URL("../src/components/results/ModelComparisonSection.tsx", import.meta.url), "utf8");

test("Results 保持四个业务 Tab 并使用统一结果页作用域", () => {
  assert.match(page, /className="studio-page results-page core-console-page"/);
  assert.match(page, /className="studio-tabs results-tabs"/);
  for (const tab of ["实验结论", "模型评估", "实验交付", "运行记录与审计"]) {
    assert.ok(page.includes(tab), `缺少 Results Tab：${tab}`);
  }
  assert.match(page, /className="results-tab-panel"/);
});

test("Results 首屏显示轻量运行上下文和工程化结果摘要", () => {
  assert.match(page, /className="results-context-strip"/);
  for (const label of ["运行状态", "最佳模型", "主指标", "Run ID"]) {
    assert.ok(page.includes(`label="${label}"`), `缺少结果上下文：${label}`);
  }
  assert.match(overview, /result-conclusion-card result-summary-panel/);
  assert.match(page, /className="result-summary-notes"/);
});

test("Results 统一字段字体、排行榜表格和交付步骤卡", () => {
  assert.match(styles, /\.results-page \.studio-metric strong \{[\s\S]*font-size: 14px/);
  assert.match(styles, /\.results-page \.studio-section-heading h2,[\s\S]*font-size: 18px/);
  assert.match(styles, /\.results-page \.numeric-cell \{[\s\S]*text-align: right/);
  assert.match(comparison, /className="studio-panel results-ranking-panel"/);
  assert.equal((page.match(/delivery-step-card/g) ?? []).length, 4);
});

test("Results 高级证据保持折叠且小屏布局不横向溢出", () => {
  assert.match(page, /className="studio-panel audit-raw-logs"/);
  assert.match(evaluation, /className="evaluation-data-table"/);
  assert.match(
    styles,
    /@media \(max-width: 620px\)[\s\S]*\.results-context-strip,[\s\S]*grid-template-columns: 1fr/,
  );
  assert.match(
    styles,
    /@media \(max-width: 620px\)[\s\S]*\.results-tabs \{[\s\S]*grid-template-columns: repeat\(2/,
  );
});

test("模型详细评估随详情展开自动加载且不显示冗余加载按钮", () => {
  assert.doesNotMatch(evaluation, />加载详细评估<\/button>/);
  assert.match(page, /onToggle=\{\(event\) => \{[\s\S]*if \(event\.currentTarget\.open/);
  assert.match(page, /workflowStore\.loadEvaluationArtifact\(runId, row\.model_id\)/);
  assert.match(evaluation, />重试<\/button>/);
});

test("最佳模型优先展示评估并将参数表降为辅助折叠内容", () => {
  assert.ok(page.indexOf("<ModelEvaluationPanel") < page.indexOf('className="model-parameter-disclosure"'));
  assert.match(page, /open=\{isBest\}/);
  assert.match(evaluation, /<ConfusionMatrixHeatmap/);
  assert.match(evaluation, /title="分类报告"/);
  assert.doesNotMatch(evaluation, /逐类别 Precision \/ Recall \/ F1 与样本数/);
  assert.match(evaluation, /<summary>查看混淆矩阵原始数据<\/summary>/);
  assert.match(styles, /\.evaluation-table \{[\s\S]*overflow-x: auto/);
  assert.match(styles, /\.model-detail-content \{[^}]*min-width: 0/);
});
