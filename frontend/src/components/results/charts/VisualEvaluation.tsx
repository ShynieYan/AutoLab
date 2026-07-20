import type { EvaluationArtifact } from "../../../types/p0";
import { ChartErrorBoundary } from "./ChartErrorBoundary";
import { ConfusionMatrixHeatmap } from "./ConfusionMatrixHeatmap";
import { PrecisionRecallChart } from "./PrecisionRecallChart";
import { PredictionTruthChart } from "./PredictionTruthChart";
import { ResidualPlot } from "./ResidualPlot";
import { RocCurveChart } from "./RocCurveChart";

export function VisualEvaluation({ artifact }: { artifact: EvaluationArtifact }) {
  return (
    <section className="visual-evaluation" aria-labelledby={`visual-evaluation-${artifact.model_id}`}>
      <div className="visual-evaluation-heading"><div><span className="studio-kicker">评估图表</span><h5 id={`visual-evaluation-${artifact.model_id}`}>模型评估可视化</h5></div><span>数据来自已保存的评估结果</span></div>
      <ChartErrorBoundary resetKey={`${artifact.model_id}:${String(artifact.trial_id)}:${artifact.task_type}`}>
        {artifact.classification ? (
          <div className="visual-chart-grid">
            <ConfusionMatrixHeatmap artifact={artifact.classification.confusion_matrix} />
            {artifact.task_type === "binary_classification" ? <>
              <RocCurveChart curve={artifact.classification.roc_curve} />
              <PrecisionRecallChart curve={artifact.classification.precision_recall_curve} />
            </> : null}
          </div>
        ) : null}
        {artifact.regression ? (
          <div className="visual-chart-grid regression">
            <PredictionTruthChart evaluation={artifact.regression} />
            <ResidualPlot evaluation={artifact.regression} />
          </div>
        ) : null}
      </ChartErrorBoundary>
    </section>
  );
}
