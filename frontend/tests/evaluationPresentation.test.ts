import assert from "node:assert/strict";
import test from "node:test";

import {
  confusionMatrixRows,
  evaluationWarningMessage,
  formatEvaluationMetric,
  isRenderableConfusionMatrix,
  selectDisplayMetrics
} from "../src/components/results/evaluationPresentation.ts";

test("selects finite binary metrics and omits null values", () => {
  const metrics = selectDisplayMetrics("binary_classification", {
    accuracy: 0.9,
    precision: null,
    recall: 0.8,
    f1: 0.85,
    macro_f1: 0.84,
    roc_auc: Number.NaN,
    pr_auc: 0.76
  });
  assert.deepEqual(metrics.map((item) => item.key), ["accuracy", "recall", "f1", "macro_f1", "pr_auc"]);
  assert.equal(metrics.at(-1)?.label, "PR-AUC（曲线面积）");
});

test("multiclass and regression use task-specific scalar metrics", () => {
  const multiclass = selectDisplayMetrics("multiclass_classification", {
    accuracy: 0.8,
    macro_precision: 0.7,
    macro_recall: 0.6,
    macro_f1: 0.65,
    weighted_f1: 0.78,
    roc_auc: 0.99
  });
  assert.deepEqual(multiclass.map((item) => item.key), ["accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1"]);
  const regression = selectDisplayMetrics("regression", { mae: 1, mse: 2, rmse: 1.4142, r2: -0.25 });
  assert.deepEqual(regression.map((item) => item.key), ["mae", "mse", "rmse", "r2"]);
  assert.equal(formatEvaluationMetric(regression[3].value), "-0.2500");
});

test("confusion matrix rows preserve actual rows and predicted columns", () => {
  const artifact = { labels: ["A", "B"], matrix: [[45, 3], [2, 50]], normalized_matrix: null };
  assert.equal(isRenderableConfusionMatrix(artifact), true);
  assert.deepEqual(confusionMatrixRows(artifact), [
    { actualLabel: "A", predictedValues: [45, 3] },
    { actualLabel: "B", predictedValues: [2, 50] }
  ]);
  assert.equal(isRenderableConfusionMatrix({ ...artifact, matrix: [[1], [2, 3]] }), false);
  const labels = Array.from({ length: 21 }, (_, index) => String(index));
  assert.equal(isRenderableConfusionMatrix({ labels, matrix: labels.map(() => labels.map(() => 0)), normalized_matrix: null }), false);
});

test("warning mapping keeps known and unknown warnings visible", () => {
  assert.match(evaluationWarningMessage("POSITIVE_LABEL_UNAVAILABLE"), /正类/);
  assert.match(evaluationWarningMessage("UNKNOWN_FUTURE_WARNING", "原始后端提示"), /UNKNOWN_FUTURE_WARNING：原始后端提示/);
});
