import assert from "node:assert/strict";
import test from "node:test";
import { comparisonCheckRows, comparisonDelta, comparisonPresentation, comparisonRows, controlModeLabel, historyStatusLabel, recordedTimeline } from "../src/components/history/historyPresentation.ts";
import type { ExperimentComparisonResponse } from "../src/types/p0.ts";

test("实验历史展示中文状态、控制模式和真实时间线降级", () => {
  assert.equal(historyStatusLabel("completed"), "已完成");
  assert.equal(controlModeLabel("hybrid"), "AutoLab 辅助设计");
  const timeline = recordedTimeline([
    { code: "data_reviewed", label: "数据分析完成", status: "unavailable", occurred_at: null, source: null },
    { code: "run_started", label: "实验启动", status: "recorded", occurred_at: "2026-07-20T10:00:00Z", source: "Run Service" }
  ]);
  assert.equal(timeline[0].timeLabel, "暂无真实记录");
  assert.notEqual(timeline[1].timeLabel, "暂无真实记录");
});

test("实验对比保留后端差异标记和历史来源", () => {
  const item = { run_id: "run-a", experiment_name: "A", dataset_id: "d", dataset_name: "d.csv", created_time: "2026-07-20T10:00:00Z", status: "completed", task_type: "classification", best_model: "rf", best_score: 0.8, metric: "f1", control_mode: "hybrid" as const, plan_id: "p", plan_revision: 1, artifact_available: true, optimization_insight_count: 2 };
  const comparison = {
    experiment_a: item, experiment_b: { ...item, run_id: "run-b", experiment_name: "B" },
    design_comparison: [{ field: "metric", label: "评价指标", experiment_a: "accuracy", experiment_b: "macro_f1", changed: true, source: "Confirmed Plan" }],
    result_comparison: { best_model_a: "rf", best_model_b: "xgb", best_score_a: 0.8, best_score_b: 0.85, metric_a: "accuracy", metric_b: "macro_f1", score_delta: null, directly_comparable: false, cv_std_a: 0.04, cv_std_b: 0.02, evaluation_metrics_a: {}, evaluation_metrics_b: {}, ranking_a: [], ranking_b: [], warning_codes_a: [], warning_codes_b: [] },
    insights: [{ code: "SCORE_DELTA", message: "实验B分数提高。", source: "Experiment History" as const }],
    comparability: { schema_version: "1.0", run_a: "run-a", run_b: "run-b", status: "not_comparable", checks: { task: true, metric: false }, reasons: ["评价指标不同或缺失"] }
  } satisfies ExperimentComparisonResponse;
  const rows = comparisonRows(comparison);
  assert.equal(rows[0].changed, true);
  assert.equal(rows[0].source, "已确认方案");
  assert.equal(comparison.insights[0].source, "Experiment History");
  assert.equal(comparisonPresentation(comparison).label, "不可直接比较");
  assert.deepEqual(comparisonCheckRows(comparison).map((item) => item.result), ["一致", "不一致或缺失"]);
  assert.equal(comparisonDelta(comparison), "不可直接比较");
});

test("空对比返回空行", () => assert.deepEqual(comparisonRows(null), []));

test("仅在后端确认直接可比时展示带符号的分数差", () => {
  const item = { run_id: "run-a", experiment_name: "A", dataset_id: "d", dataset_name: "d.csv", created_time: "2026-07-20T10:00:00Z", status: "completed", task_type: "classification", best_model: "rf", best_model_display_name: "随机森林", best_score: 0.8, metric: "f1", control_mode: "hybrid" as const, plan_id: "p", plan_revision: 1, artifact_available: true, optimization_insight_count: 0 };
  const comparison = {
    experiment_a: item, experiment_b: { ...item, run_id: "run-b", experiment_name: "B", best_score: 0.85 },
    design_comparison: [], insights: [],
    result_comparison: { best_model_a: "rf", best_model_b: "xgb", best_score_a: 0.8, best_score_b: 0.85, metric_a: "f1", metric_b: "f1", score_delta: 0.05, directly_comparable: true, cv_std_a: null, cv_std_b: null, evaluation_metrics_a: {}, evaluation_metrics_b: {}, ranking_a: [], ranking_b: [], warning_codes_a: [], warning_codes_b: [] },
    comparability: { schema_version: "1.0", run_a: "run-a", run_b: "run-b", status: "comparable", checks: { task: true, dataset_hash: true, metric: true }, reasons: [] },
  } satisfies ExperimentComparisonResponse;
  assert.equal(comparisonPresentation(comparison).label, "可以直接比较");
  assert.equal(comparisonDelta(comparison), "+0.0500");
});
