import type { EvaluationArtifact } from "../../../types/p0";
import { ChartErrorBoundary } from "./ChartErrorBoundary";
import { PrecisionRecallChart } from "./PrecisionRecallChart";
import { PredictionTruthChart } from "./PredictionTruthChart";
import { ResidualPlot } from "./ResidualPlot";
import { RocCurveChart } from "./RocCurveChart";

export function VisualEvaluation({ artifact }: { artifact: EvaluationArtifact }) {
  return (
    <section className="visual-evaluation" aria-labelledby={`visual-evaluation-${artifact.model_id}`}>
      <div className="visual-evaluation-heading"><div><span className="studio-kicker">曲线评估</span><h5 id={`visual-evaluation-${artifact.model_id}`}>{artifact.classification ? "ROC / PR 曲线" : "预测与残差"}</h5></div><span>数据来自已保存的 OOF 评估结果</span></div>
      <ChartErrorBoundary resetKey={`${artifact.model_id}:${String(artifact.trial_id)}:${artifact.task_type}`}>
        {artifact.classification ? (
          <div className="visual-chart-grid">
            <>
              <RocCurveChart curve={artifact.classification.roc_curve} status={artifact.classification.roc_status} reason={artifact.classification.roc_unavailable_reason}/>
              <PrecisionRecallChart curve={artifact.classification.precision_recall_curve} status={artifact.classification.pr_status} reason={artifact.classification.pr_unavailable_reason}/>
            </>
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
