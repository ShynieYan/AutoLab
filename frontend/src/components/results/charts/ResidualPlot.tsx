import type { RegressionEvaluation } from "../../../types/p0";
import { RegressionScatterChart } from "./RegressionScatterChart";

export function ResidualPlot({ evaluation }: { evaluation: RegressionEvaluation }) {
  return <RegressionScatterChart evaluation={evaluation} mode="residual" />;
}
