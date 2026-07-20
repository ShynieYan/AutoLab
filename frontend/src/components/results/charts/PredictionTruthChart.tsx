import type { RegressionEvaluation } from "../../../types/p0";
import { RegressionScatterChart } from "./RegressionScatterChart";

export function PredictionTruthChart({ evaluation }: { evaluation: RegressionEvaluation }) {
  return <RegressionScatterChart evaluation={evaluation} mode="prediction" />;
}
