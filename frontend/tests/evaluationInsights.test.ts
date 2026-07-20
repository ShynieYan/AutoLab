import assert from "node:assert/strict";
import test from "node:test";

import { buildAnalystInterpretation, buildEvaluationRuleInsights } from "../src/components/results/evaluationInsights.ts";
import type { AnalysisReport, EvaluationArtifactResponse } from "../src/types/p0.ts";

function analysis(overrides: Partial<AnalysisReport> = {}): AnalysisReport {
  return {
    schema_version: "1.0",
    experiment_id: "experiment-1",
    run_id: "run-1",
    round_id: 1,
    best_model: "random_forest",
    primary_metric: "macro_f1",
    metric_direction: "maximize",
    score: 0.9,
    recommendation: "save_model",
    reasons: [{ code: "BEST_SCORE", message: "Best validation score among evaluated models." }],
    warnings: [],
    summary: "Random Forest achieved the best validation performance.",
    ...overrides
  };
}

function classificationResponse(): EvaluationArtifactResponse {
  return {
    available: true,
    run_id: "run-1",
    model_id: "random_forest",
    reason: null,
    artifact: {
      scalar_metrics: { accuracy: 0.95, macro_recall: 0.7, roc_auc: 0.92, pr_auc: 0.65 },
      classification: {
        class_metrics: [
          { label: "majority", precision: 0.95, recall: 0.95, f1: 0.95, support: 90 },
          { label: "minority", precision: 0.7, recall: 0.5, f1: 0.58, support: 10 }
        ]
      },
      regression: null
    }
  } as EvaluationArtifactResponse;
}

function regressionResponse(): EvaluationArtifactResponse {
  return {
    available: true,
    run_id: "run-1",
    model_id: "ridge",
    reason: null,
    artifact: {
      scalar_metrics: { r2: -0.2, mae: 2, rmse: 4 },
      classification: null,
      regression: {}
    }
  } as EvaluationArtifactResponse;
}

test("keeps Analyst text and source data unchanged when Analysis and Evaluation exist", () => {
  const report = analysis();
  const analyst = buildAnalystInterpretation(report);
  assert.equal(analyst.available, true);
  assert.equal(analyst.summary, report.summary);
  assert.deepEqual(analyst.reasons, report.reasons);
  assert.equal(buildEvaluationRuleInsights(classificationResponse()).length, 3);
});

test("no Analysis and empty warnings degrade safely", () => {
  const missing = buildAnalystInterpretation(null);
  assert.equal(missing.available, false);
  assert.deepEqual(missing.reasons, []);
  assert.deepEqual(missing.warnings, []);
  assert.deepEqual(buildAnalystInterpretation(analysis({ warnings: [] })).warnings, []);
});

test("classification rules identify recall and ROC/PR risks", () => {
  const insights = buildEvaluationRuleInsights(classificationResponse());
  assert.deepEqual(insights.map((item) => item.code), [
    "ACCURACY_MACRO_RECALL_GAP",
    "MINORITY_RECALL_LOW",
    "ROC_PR_GAP"
  ]);
  assert.ok(insights.every((item) => item.source === "Evaluation Rule"));
});

test("regression rules identify negative R2 and RMSE/MAE gap", () => {
  const insights = buildEvaluationRuleInsights(regressionResponse());
  assert.deepEqual(insights.map((item) => item.code), ["NEGATIVE_R2", "RMSE_MAE_GAP"]);
});

test("missing or unavailable Artifact never invents an Evaluation interpretation", () => {
  assert.deepEqual(buildEvaluationRuleInsights(null), []);
  assert.deepEqual(buildEvaluationRuleInsights({
    available: false,
    run_id: "run-1",
    model_id: "random_forest",
    reason: "artifact_not_available",
    artifact: null
  }), []);
});
