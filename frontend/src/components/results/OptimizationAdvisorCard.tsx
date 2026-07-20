import { CheckCircle2, Lightbulb, TriangleAlert } from "lucide-react";
import type { OptimizationInsight } from "../../types/p0";
import { optimizationAdvisorState, optimizationSourceLabel } from "./optimizationPresentation";

export function OptimizationAdvisorCard({ insights, loading, error }: { insights: OptimizationInsight[]; loading: boolean; error: string | null }) {
  const state = optimizationAdvisorState(insights, loading, error);
  return <section className="studio-panel optimization-advisor" aria-labelledby="optimization-advisor-title">
    <div className="studio-section-heading"><div><span className="studio-kicker">规则型优化顾问</span><h2 id="optimization-advisor-title">实验优化建议</h2></div><Lightbulb size={20}/></div>
    <p className="studio-note">建议由实验历史与真实评估数据的确定性规则生成，不会自动修改方案或重新训练。</p>
    {state === "loading" ? <div className="advisor-empty">正在分析可用实验资产…</div> : state === "error" ? <div className="studio-alert danger" role="alert">{error}</div> : state === "ready" ? <div className="advisor-list">{insights.map((item) => <article key={item.id} className={`advisor-item ${item.severity}`}><div className="advisor-title"><TriangleAlert size={17}/><div><strong>{item.title}</strong><span>{severityLabel(item.severity)}</span></div></div><p>{item.description}</p><div className="advisor-evidence"><b>分析证据</b>{item.evidence.map((evidence) => <code key={evidence}>{evidence}</code>)}</div><div className="advisor-action"><b>推荐行动</b><p>{item.recommendation}</p></div><small>来源：{optimizationSourceLabel(item.source)}</small></article>)}</div> : <div className="advisor-empty"><CheckCircle2 size={20}/><div><strong>当前没有触发优化建议</strong><p>现有结果未达到规则阈值，或历史与评估数据不足。</p></div></div>}
  </section>;
}

function severityLabel(severity: OptimizationInsight["severity"]) { return severity === "important" ? "重要" : severity === "warning" ? "警告" : "提示"; }
