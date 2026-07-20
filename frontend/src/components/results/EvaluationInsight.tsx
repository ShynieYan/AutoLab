import { AlertTriangle, CheckCircle2, RefreshCcw } from "lucide-react";

import type { EvaluationArtifactResponse } from "../../types/p0";
import { buildEvaluationRuleInsights } from "./evaluationInsights";

export function EvaluationInsight({
  response,
  loading,
  error,
  onLoad
}: {
  response: EvaluationArtifactResponse | null;
  loading: boolean;
  error: string | null;
  onLoad: () => void;
}) {
  const insights = buildEvaluationRuleInsights(response);
  return (
    <section className="insight-section" aria-labelledby="evaluation-insight-title">
      <div className="insight-section-heading"><h3 id="evaluation-insight-title">Evaluation补充解释</h3><span className="source-badge rule">Source: Evaluation Rule</span></div>
      {!response && !loading && !error ? (
        <div className="insight-load-state"><p>加载最佳模型Artifact后，可运行确定性评估解释规则。</p><button className="secondary-button compact" type="button" onClick={onLoad}>加载评估解释</button></div>
      ) : null}
      {loading ? <p className="evaluation-inline-state"><RefreshCcw className="spin" size={15} /> 正在加载最佳模型评估…</p> : null}
      {error ? <div className="studio-alert danger">{error}<button className="text-button" type="button" onClick={onLoad}>重试</button></div> : null}
      {response && !response.available ? <p className="evaluation-inline-state"><AlertTriangle size={15} /> 该模型的Evaluation Artifact不可用，Analyst结论仍可正常查看。</p> : null}
      {response?.available && !insights.length ? <p className="insight-empty"><CheckCircle2 size={16} /> 当前指标未触发额外的Evaluation规则提示。</p> : null}
      {insights.length ? <ul className="insight-list evaluation-rule-list">{insights.map((insight) => <li key={insight.code} className={insight.tone}><AlertTriangle size={16} /><div><span>{insight.message}</span><small>Source: {insight.source}</small></div></li>)}</ul> : null}
    </section>
  );
}
