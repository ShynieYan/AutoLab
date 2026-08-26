import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { topPermutationItems } from "../src/components/results/evaluationPresentation.ts";

const comparison = readFileSync(new URL("../src/components/results/ModelComparisonSection.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/components/results/ModelEvaluationPanel.tsx", import.meta.url), "utf8");
const diagnostics = readFileSync(new URL("../src/components/results/charts/ModelDiagnostics.tsx", import.meta.url), "utf8");
const page = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("模型评估以统一比较 Artifact 展示排行榜、性能耗时和 Fold 分布", () => {
  assert.match(page, /summary\?\.model_comparison/);
  for (const text of ["最佳模型摘要", "模型排行榜", "模型性能对比", "性能—训练耗时", "Fold 分数分布", "序列化模型大小"]) assert.match(comparison, new RegExp(text));
  assert.match(comparison, /metric_direction === "maximize"/);
  assert.match(comparison, /comparison-model-legend/);
  assert.match(comparison, /chartTheme\.colors\.categorical/);
  assert.doesNotMatch(comparison, /truncate\(row\.display_name, 10\)/);
  assert.doesNotMatch(comparison, /Pareto|雷达图|综合评分/);
});

test("最佳模型默认展开并独占 Learning Curve 与 Permutation Importance", () => {
  assert.match(page, /open=\{isBest\}/);
  assert.match(detail, /isBest && artifact/);
  assert.match(diagnostics, /训练集分数/);
  assert.match(diagnostics, /验证集分数/);
  assert.match(diagnostics, /排列特征重要性 · Top 15/);
  assert.match(diagnostics, /不代表因果关系/);
});

test("Learning Curve 展示指标纵轴并区分指标和诊断耗时", () => {
  assert.match(diagnostics, /metricLabel\(curve\.metric\)/);
  assert.match(diagnostics, /comparison-grid-line/);
  assert.match(diagnostics, /learning-y-axis-label/);
  assert.match(diagnostics, /指标：\{displayMetric\}/);
  assert.match(diagnostics, /诊断耗时：\{curve\.diagnostic_time_sec\.toFixed\(2\)\} 秒/);
  assert.doesNotMatch(diagnostics, /\{curve\.metric\} · \{curve\.diagnostic_time_sec/);
});

test("缺失、失败和旧版本诊断状态均有明确文案", () => {
  for (const text of ["旧版本未记录", "未生成", "生成失败", "不可用"]) assert.match(diagnostics, new RegExp(text));
  assert.match(comparison, /该实验创建于旧版本/);
  assert.match(comparison, /训练失败/);
});

test("大量特征仅默认展示 Top 15 且完整数据仍保留", () => {
  const items = Array.from({ length: 80 }, (_, index) => ({ feature: `feature-${index}` }));
  assert.equal(topPermutationItems(items).length, 15);
  assert.equal(topPermutationItems(items, 200).length, 80);
  assert.match(diagnostics, /artifact\.items\.map/);
});

test("长模型名和窄屏图表使用截断或内部滚动，不扩大页面", () => {
  assert.match(comparison, /title=\{row\.display_name\}/);
  assert.match(styles, /\.comparison-svg-wrap \{[^}]*overflow-x: auto/);
  assert.match(styles, /\.importance-row strong \{[^}]*text-overflow: ellipsis/);
  assert.match(styles, /@media \(max-width: 760px\)[\s\S]*\.comparison-chart-grid \{ grid-template-columns: 1fr/);
});

test("Fold 原始数据展开不会拉伸性能图并移动图例", () => {
  assert.match(styles, /\.comparison-chart-grid \{[^}]*align-items: stretch/);
  assert.match(styles, /\.comparison-chart-panel \{[^}]*align-content: start/);
  assert.match(styles, /\.comparison-model-legend \{[^}]*margin: 10px auto 0/);
});
