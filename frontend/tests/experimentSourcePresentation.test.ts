import assert from "node:assert/strict";
import test from "node:test";

import { experimentControlModeLabel, experimentDesignRationale, experimentSourceRows } from "../src/components/results/experimentSourcePresentation.ts";
import type { ExperimentSourceSummary } from "../src/types/p0.ts";

const source: ExperimentSourceSummary = {
  plan_id: "plan-1", revision: 3, control_mode: "hybrid", confirmed_at: "2026-07-19T10:00:00Z", dataset_id: "dataset-1",
  task_type: "classification", target: "outcome", group: "patient_id", metric: "macro_f1",
  validation: "group_k_fold", models: ["随机森林", "逻辑回归"], search_budget: "standard",
  decisions: [
    { field: "metric", label: "评价指标", value: "macro_f1", display_value: "Macro F1", source: "planner", locked: false, reason: "类别不均衡，需平等评价各类别。" },
    { field: "validation", label: "验证策略", value: "group_k_fold", display_value: "Group K-Fold", source: "user", locked: true, reason: "避免同一受试者跨训练集和验证集。" },
    { field: "models", label: "模型范围", value: ["random_forest"], display_value: "随机森林", source: "planner", locked: false, reason: "对比非线性模型。" }
  ]
};

test("Results实验来源卡完整展示Confirmed Plan字段", () => {
  assert.equal(experimentControlModeLabel(source.control_mode), "AutoLab 辅助设计");
  const rows = experimentSourceRows(source);
  assert.equal(rows.find((item) => item.label === "目标变量")?.value, "outcome");
  assert.equal(rows.find((item) => item.label === "模型范围")?.value, "随机森林、逻辑回归");
});

test("实验设计解释原样保留后端reason和source", () => {
  const reasons = experimentDesignRationale(source);
  assert.equal(reasons.length, 3);
  assert.equal(reasons[0].reason, "类别不均衡，需平等评价各类别。");
  assert.equal(reasons[1].source, "user");
  assert.deepEqual(experimentDesignRationale(null), []);
});
