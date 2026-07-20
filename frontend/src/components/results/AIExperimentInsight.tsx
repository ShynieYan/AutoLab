import { CheckCircle2, Sparkles, Trophy } from "lucide-react";

import type { AnalysisReport, EvaluationArtifactResponse, ExperimentRunResult, ExperimentSourceSummary } from "../../types/p0";
import { ExperimentDesignRationale } from "./ExperimentSourceCard";
import { EvaluationInsight } from "./EvaluationInsight";
import { buildAnalystInterpretation } from "./evaluationInsights";
import { RiskSummary } from "./RiskSummary";

export function AIExperimentInsight({
  analysis,
  result,
  evaluationResponse,
  evaluationLoading,
  evaluationError,
  onLoadEvaluation,
  experimentSource
}: {
  analysis: AnalysisReport | null;
  result: ExperimentRunResult;
  evaluationResponse: EvaluationArtifactResponse | null;
  evaluationLoading: boolean;
  evaluationError: string | null;
  onLoadEvaluation: () => void;
  experimentSource: ExperimentSourceSummary | null;
}) {
  const insight = buildAnalystInterpretation(analysis);
  if (!insight.available || !analysis) {
    return (
      <section className="studio-panel ai-interpretation-panel" aria-labelledby="ai-interpretation-title">
        <div className="ai-summary-heading"><div><span className="studio-kicker"><Sparkles size={15} /> AI-assisted Analysis</span><h2 id="ai-interpretation-title">实验解释暂不可用</h2><p>当前Summary未包含AnalysisReport，基础结果与Evaluation指标仍可查看。</p></div><span className="source-badge">rule based</span></div>
      </section>
    );
  }
  const tone = analysis.recommendation === "save_model" ? "success" : analysis.recommendation === "accept_with_warning" ? "warning" : "danger";
  return (
    <section className={`studio-panel ai-interpretation-panel ${tone}`} aria-labelledby="ai-interpretation-title">
      <div className="ai-summary-heading">
        <div><span className="studio-kicker"><Sparkles size={15} /> AI-assisted Analysis</span><h2 id="ai-interpretation-title">AI Experiment Interpretation</h2><p>{insight.summary}</p></div>
        <span className="source-badge prominent">rule based</span>
      </div>
      <div className="ai-summary-metrics insight-primary-facts">
        <div><Trophy size={22} /><span>Recommended Model</span><strong>{insight.recommendedModel || "-"}</strong></div>
        <div><span>Recommendation</span><strong>{recommendationLabel(analysis.recommendation)}</strong><small>Source: Analyst</small></div>
        <div><span>Primary Metric</span><strong>{analysis.primary_metric}</strong></div>
        <div><span>Best Score</span><strong>{analysis.score === null ? "-" : analysis.score.toFixed(4)}</strong></div>
        <div><span>Evaluated Models</span><strong>{result.ranking.length}</strong></div>
        <div><span>Flash Assessment</span><strong>{flashAssessment(result)}</strong></div>
      </div>
      <section className="insight-section" aria-labelledby="recommendation-reasons-title">
        <div className="insight-section-heading"><h3 id="recommendation-reasons-title">推荐原因</h3><span className="source-badge">Source: Analyst</span></div>
        {insight.reasons.length ? <ul className="insight-list reason-list">{insight.reasons.map((reason) => <li key={reason.code}><CheckCircle2 size={16} /><div><span>{reason.message}</span><small>Source: Analyst</small></div></li>)}</ul> : <p className="insight-empty">Analyst未返回推荐原因。</p>}
      </section>
      <ExperimentDesignRationale source={experimentSource} />
      <RiskSummary analystWarnings={insight.warnings} evaluationWarnings={evaluationResponse?.available && evaluationResponse.artifact ? evaluationResponse.artifact.warnings : []} />
      <EvaluationInsight response={evaluationResponse} loading={evaluationLoading} error={evaluationError} onLoad={onLoadEvaluation} />
      <section className="insight-next-step"><div><span>下一步建议</span><strong>{recommendationLabel(analysis.recommendation)}</strong></div><small>Source: Analyst recommendation · 未调用LLM</small></section>
      <div className="ai-top-models">
        <h3>Top 5 Models</h3>
        <div className="table-wrap studio-table-card"><table><thead><tr><th>Rank</th><th>Model</th><th>Metric</th><th>Score</th><th>Stability</th><th>Status</th></tr></thead><tbody>{result.ranking.slice(0, 5).map((row) => <tr key={row.model_id}><td>{row.rank}</td><td>{row.model_id}</td><td>{row.metric}</td><td>{Number.isFinite(row.score) ? row.score.toFixed(4) : "-"}</td><td>{modelStability(result, row.model_id)}</td><td>{row.model_id === insight.recommendedModel ? "Recommended" : "Completed"}</td></tr>)}</tbody></table></div>
      </div>
    </section>
  );
}

function recommendationLabel(value: AnalysisReport["recommendation"]): string {
  const labels: Record<AnalysisReport["recommendation"], string> = {
    save_model: "Save Model",
    accept_with_warning: "Accept With Warning",
    optimize: "Optimize",
    review_risk: "Review Risk",
    no_valid_model: "No Valid Model"
  };
  return labels[value];
}

function flashAssessment(result: ExperimentRunResult): string {
  const raw = result.metrics._deployment_constraints;
  if (!raw || typeof raw !== "object") return "Unavailable";
  const report = raw as { flash_limit_enabled?: boolean; flash_limit_kb?: number | null; flash_evaluations?: Record<string, { satisfied?: boolean }> };
  if (!report.flash_limit_enabled) return "Not limited";
  const values = Object.values(report.flash_evaluations ?? {});
  const filtered = values.filter((item) => item.satisfied === false).length;
  return filtered ? `${filtered} model(s) filtered · ${report.flash_limit_kb} KB` : `Pass · ${report.flash_limit_kb} KB`;
}

function modelStability(result: ExperimentRunResult, modelId: string): string {
  const values = result.metrics[modelId]?.best_fold_scores;
  if (!Array.isArray(values)) return "Unavailable";
  const scores = values.filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  if (scores.length < 2) return "Unavailable";
  const mean = scores.reduce((sum, value) => sum + value, 0) / scores.length;
  const standardDeviation = Math.sqrt(scores.reduce((sum, value) => sum + (value - mean) ** 2, 0) / scores.length);
  return standardDeviation < 0.05 ? `Stable · σ ${standardDeviation.toFixed(3)}` : `Variable · σ ${standardDeviation.toFixed(3)}`;
}
