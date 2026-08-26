import assert from "node:assert/strict";
import test from "node:test";

import { controlModeGuidance, controlModeOptions, displayDecision, proposalRows, reviewState, riskClass, sourceLabel } from "../src/components/setup/setupPresentation.ts";
import type { AIReview, PlanPreviewV2 } from "../src/types/setupV2.ts";

function review(): AIReview {
  return {
    schema_version: "2.0",
    dataset_id: "dataset-1",
    dataset_facts: { task_type: "binary_classification", task_type_label: "二分类", target_column: "target", sample_count: 100, feature_count: 8, missing_rate: 0.02, target_distribution: [] },
    risks: [{ risk_code: "CLASS_IMBALANCE", level: "警告", title: "类别分布不均衡", description: "类别比例差异较大。", impact: "少数类别可能漏检。", suggestion: "关注 Macro F1。" }],
    questions: [],
    configuration_options: { metrics: [], validations: [], models: [], search_budgets: [] },
    source: "rule_based"
  };
}

test("数据分析状态在缺少结果时安全降级，不生成前端解释", () => {
  assert.equal(reviewState(null, false, null).state, "missing");
  assert.equal(reviewState(null, false, "后端不可用").state, "error");
  assert.equal(reviewState(null, true, null).state, "loading");
  assert.equal(reviewState(review(), false, null).state, "ready");
});

test("风险等级映射与中文风险内容保持稳定", () => {
  const item = review().risks[0];
  assert.equal(item.title, "类别分布不均衡");
  assert.equal(riskClass(item.level), "warning");
  assert.equal(riskClass("严重"), "critical");
  assert.equal(riskClass("提示"), "info");
});

test("字段来源使用中文用户视角展示", () => {
  assert.equal(sourceLabel("user"), "用户设置");
  assert.equal(sourceLabel("planner"), "AI推荐");
  assert.equal(sourceLabel("default"), "系统默认");
});

test("三种实验控制方式均提供中文解释", () => {
  assert.deepEqual(controlModeOptions.map((item) => item.title), ["AutoLab 自动设计", "AutoLab 辅助设计", "专家配置"]);
  assert.ok(controlModeOptions.every((item) => item.description.length > 10));
});

test("三种控制方式明确用户与系统的设置分工", () => {
  assert.match(controlModeGuidance.ai_auto.description, /系统推荐/);
  assert.match(controlModeGuidance.hybrid.description, /锁定/);
  assert.match(controlModeGuidance.expert.description, /必须完整设置/);
});

test("方案字段按固定顺序展示最终值、来源和后端原因", () => {
  const decision = { value: "macro_f1", display_value: "Macro F1", source: "planner" as const, locked: false, reason: "后端分析依据。" };
  const decisions = Object.fromEntries(["target", "group", "positive_class", "features", "metric", "validation", "models", "search_budget", "resource_constraints"].map((field) => [field, decision]));
  const preview = { decisions } as unknown as PlanPreviewV2;
  const rows = proposalRows(preview);
  assert.equal(rows.length, 9);
  assert.equal(rows[0].label, "目标变量");
  assert.equal(rows[4].decision.reason, "后端分析依据。");
  assert.equal(displayDecision(rows[4].decision), "Macro F1");
});
