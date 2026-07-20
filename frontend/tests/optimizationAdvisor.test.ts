import assert from "node:assert/strict";
import test from "node:test";
import { optimizationAdvisorState, optimizationSourceLabel } from "../src/components/results/optimizationPresentation.ts";
import type { OptimizationInsight } from "../src/types/p0.ts";

const insight: OptimizationInsight = {
  id: "metric_gap", type: "metric_issue", severity: "important", title: "类别指标存在差异",
  description: "Accuracy高于Macro F1。", evidence: ["Accuracy=0.90", "Macro F1=0.70"],
  recommendation: "检查逐类指标。", source: "Evaluation Rule"
};

test("优化建议展示状态由后端建议决定", () => {
  assert.equal(optimizationAdvisorState([insight], false, null), "ready");
  assert.equal(optimizationAdvisorState([], false, null), "empty");
  assert.equal(optimizationAdvisorState([], true, null), "loading");
  assert.equal(optimizationAdvisorState([], false, "failed"), "error");
});

test("建议来源使用中文规则标签且不伪装LLM", () => {
  assert.equal(optimizationSourceLabel("Evaluation Rule"), "评估规则");
  assert.equal(optimizationSourceLabel("Experiment History Rule"), "实验历史规则");
});
