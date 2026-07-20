import type { CurveArtifact, RegressionPoint } from "../../../types/p0";

export type PlotBox = { left: number; top: number; width: number; height: number };
export type NumericDomain = { min: number; max: number };
export type ScatterCoordinate = { x: number; y: number; point: RegressionPoint };

export const DEFAULT_PLOT_BOX: PlotBox = { left: 58, top: 18, width: 354, height: 236 };

export function validCurve(curve: CurveArtifact | null): curve is CurveArtifact {
  return Boolean(
    curve
    && curve.x.length >= 2
    && curve.x.length === curve.y.length
    && curve.x.every(Number.isFinite)
    && curve.y.every(Number.isFinite)
  );
}

export function buildUnitCurvePath(curve: CurveArtifact, box: PlotBox = DEFAULT_PLOT_BOX): string {
  if (!validCurve(curve)) return "";
  return curve.x.map((xValue, index) => {
    const x = box.left + xValue * box.width;
    const y = box.top + (1 - curve.y[index]) * box.height;
    return `${index === 0 ? "M" : "L"}${compact(x)},${compact(y)}`;
  }).join(" ");
}

export function confusionHeatmapMode(labelCount: number): "standard" | "compact" | "hidden" {
  if (labelCount >= 20) return "hidden";
  return labelCount <= 10 ? "standard" : "compact";
}

export function matrixDimensionsValid(labels: string[], matrix: number[][], normalized: number[][] | null): boolean {
  const size = labels.length;
  const square = size > 0 && matrix.length === size && matrix.every((row) => row.length === size && row.every(Number.isFinite));
  if (!square) return false;
  return normalized === null || (normalized.length === size && normalized.every((row) => row.length === size && row.every(Number.isFinite)));
}

export function predictionTruthDomains(points: RegressionPoint[]): { x: NumericDomain; y: NumericDomain; shared: NumericDomain } | null {
  if (!validRegressionPoints(points)) return null;
  const values = points.flatMap((point) => [point.true_value, point.predicted_value]);
  const shared = paddedDomain(values, false);
  return { x: shared, y: shared, shared };
}

export function residualDomains(points: RegressionPoint[]): { x: NumericDomain; y: NumericDomain } | null {
  if (!validRegressionPoints(points)) return null;
  return {
    x: paddedDomain(points.map((point) => point.predicted_value), false),
    y: paddedDomain([0, ...points.map((point) => point.residual)], true)
  };
}

export function scatterCoordinates(
  points: RegressionPoint[],
  xDomain: NumericDomain,
  yDomain: NumericDomain,
  xValue: (point: RegressionPoint) => number,
  yValue: (point: RegressionPoint) => number,
  box: PlotBox = DEFAULT_PLOT_BOX
): ScatterCoordinate[] {
  return points.map((point) => ({
    x: scale(xValue(point), xDomain, box.left, box.left + box.width),
    y: scale(yValue(point), yDomain, box.top + box.height, box.top),
    point
  }));
}

export function scale(value: number, domain: NumericDomain, outputMin: number, outputMax: number): number {
  if (domain.max === domain.min) return (outputMin + outputMax) / 2;
  return outputMin + ((value - domain.min) / (domain.max - domain.min)) * (outputMax - outputMin);
}

export function axisTicks(domain: NumericDomain, count = 5): number[] {
  if (count < 2) return [domain.min];
  return Array.from({ length: count }, (_, index) => domain.min + (domain.max - domain.min) * index / (count - 1));
}

export function formatChartNumber(value: number): string {
  if (!Number.isFinite(value)) return "-";
  const magnitude = Math.abs(value);
  if ((magnitude > 0 && magnitude < 0.001) || magnitude >= 10000) return value.toExponential(2);
  return Number(value.toFixed(3)).toString();
}

function validRegressionPoints(points: RegressionPoint[]): boolean {
  return points.length > 0 && points.every((point) =>
    Number.isFinite(point.true_value)
    && Number.isFinite(point.predicted_value)
    && Number.isFinite(point.residual)
    && Number.isInteger(point.sample_position)
  );
}

function paddedDomain(values: number[], includeZero: boolean): NumericDomain {
  let min = Math.min(...values);
  let max = Math.max(...values);
  if (includeZero) {
    min = Math.min(min, 0);
    max = Math.max(max, 0);
  }
  if (min === max) {
    const expansion = Math.abs(min) * 0.05 || 1;
    return { min: min - expansion, max: max + expansion };
  }
  const padding = (max - min) * 0.05;
  return { min: min - padding, max: max + padding };
}

function compact(value: number): string {
  return Number(value.toFixed(3)).toString();
}
