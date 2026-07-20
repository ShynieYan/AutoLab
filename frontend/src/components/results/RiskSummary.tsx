import { AlertTriangle, CheckCircle2 } from "lucide-react";

import type { AnalysisReport, EvaluationWarning } from "../../types/p0";
import { evaluationWarningMessage } from "./evaluationPresentation";

export function RiskSummary({
  analystWarnings,
  evaluationWarnings
}: {
  analystWarnings: AnalysisReport["warnings"];
  evaluationWarnings: EvaluationWarning[];
}) {
  const empty = !analystWarnings.length && !evaluationWarnings.length;
  return (
    <section className="insight-section" aria-labelledby="risk-summary-title">
      <div className="insight-section-heading"><h3 id="risk-summary-title">风险提示</h3><span className="source-badge">多来源</span></div>
      {empty ? <p className="insight-empty"><CheckCircle2 size={16} /> 当前来源没有返回风险提示。</p> : (
        <ul className="insight-list risk-list">
          {analystWarnings.map((warning) => (
            <li key={`analyst-${warning.code}`} className={warning.severity}>
              <AlertTriangle size={16} /><div><span>{warning.message}</span><small>Source: Analyst</small></div>
            </li>
          ))}
          {evaluationWarnings.map((warning, index) => (
            <li key={`artifact-${warning.code}-${index}`} className={warning.severity}>
              <AlertTriangle size={16} /><div><span>{evaluationWarningMessage(warning.code)}</span><small>Source: Evaluation Artifact</small></div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
