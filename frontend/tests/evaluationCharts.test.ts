import assert from "node:assert/strict";
import test from "node:test";

import {
  buildUnitCurvePath,
  confusionHeatmapMode,
  DEFAULT_PLOT_BOX,
  matrixDimensionsValid,
  predictionTruthDomains,
  residualDomains,
  scatterCoordinates,
  scale,
  validCurve
} from "../src/components/results/charts/chartMath.ts";
import type { CurveArtifact, RegressionPoint } from "../src/types/p0.ts";

function curve(x: number[], y: number[], auc = 0.91): CurveArtifact {
  return { curve_type: "roc", x, y, thresholds: null, auc, source: "predict_proba", positive_label: "1" };
}

test("confusion heatmap policy covers binary, multiclass, compact, hidden, and invalid matrices", () => {
  assert.equal(confusionHeatmapMode(2), "standard");
  assert.equal(confusionHeatmapMode(3), "standard");
  assert.equal(confusionHeatmapMode(11), "compact");
  assert.equal(confusionHeatmapMode(19), "compact");
  assert.equal(confusionHeatmapMode(20), "hidden");
  assert.equal(matrixDimensionsValid(["A", "B"], [[4, 1], [2, 5]], [[0.8, 0.2], [0.286, 0.714]]), true);
  assert.equal(matrixDimensionsValid(["A", "B"], [[4], [2, 5]], null), false);
  assert.equal(matrixDimensionsValid(["A", "B"], [[4, 1], [2, 5]], [[1], [0, 1]]), false);
});

test("ROC and PR curve paths preserve artifact x/y order and every point", () => {
  const roc = curve([0, 0.25, 1], [0, 0.8, 1], 0.88);
  const path = buildUnitCurvePath(roc);
  assert.equal(validCurve(roc), true);
  assert.equal((path.match(/M/g) ?? []).length, 1);
  assert.equal((path.match(/L/g) ?? []).length, 2);
  assert.match(path, new RegExp(`${DEFAULT_PLOT_BOX.left},${DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height}`));
  assert.equal(roc.auc, 0.88, "AUC remains the Artifact value and is not recalculated");

  const pr = { ...curve([0, 0.5, 1], [1, 0.75, 0.4], 0.72), curve_type: "precision_recall" as const };
  const prPath = buildUnitCurvePath(pr);
  const expectedMiddleX = DEFAULT_PLOT_BOX.left + DEFAULT_PLOT_BOX.width * 0.5;
  const expectedMiddleY = DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height * 0.25;
  assert.match(prPath, new RegExp(`L${expectedMiddleX},${expectedMiddleY}`), "PR x maps to Recall and y maps to Precision");
  assert.equal(pr.auc, 0.72);
  assert.equal(validCurve(curve([0], [1])), false);
  assert.equal(validCurve(curve([0, 1], [1])), false);
});

test("10000 point curve is represented by one path with all segments", () => {
  const count = 10000;
  const x = Array.from({ length: count }, (_, index) => index / (count - 1));
  const y = x.map((value) => Math.sqrt(value));
  const path = buildUnitCurvePath(curve(x, y));
  assert.equal((path.match(/M/g) ?? []).length, 1);
  assert.equal((path.match(/L/g) ?? []).length, count - 1);
});

test("prediction and residual domains retain negative and extreme values and reference baselines", () => {
  const points: RegressionPoint[] = [
    { sample_position: 0, true_value: -10, predicted_value: -8, residual: -2 },
    { sample_position: 1, true_value: 5, predicted_value: 1000, residual: -995 },
    { sample_position: 2, true_value: 20, predicted_value: 18, residual: 2 }
  ];
  const prediction = predictionTruthDomains(points);
  const residual = residualDomains(points);
  assert.ok(prediction && prediction.x.min < -10 && prediction.x.max > 1000);
  assert.ok(residual && residual.y.min < -995 && residual.y.max > 2);
  assert.ok(residual && residual.y.min <= 0 && residual.y.max >= 0);
  assert.equal(points[1].residual, -995, "Residual is consumed directly from Artifact");
  assert.ok(residual && Number.isFinite(scale(0, residual.y, 1, 0)), "y=0 reference line is representable");
});

test("1500 regression points are mapped without frontend resampling", () => {
  const points: RegressionPoint[] = Array.from({ length: 1500 }, (_, index) => ({
    sample_position: index,
    true_value: index - 750,
    predicted_value: index - 749.5,
    residual: -0.5
  }));
  const domains = predictionTruthDomains(points);
  assert.ok(domains);
  const coordinates = scatterCoordinates(points, domains!.x, domains!.y, (point) => point.true_value, (point) => point.predicted_value);
  assert.equal(coordinates.length, 1500);
  assert.equal(coordinates[1499].point.sample_position, 1499);
});
