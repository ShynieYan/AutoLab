import { Activity, AlertTriangle, CheckCircle2 } from "lucide-react";
import type { EvaluationSummary } from "../../types/p0";
import { modelLabel } from "../presentation/displayLabels";
import { EvaluationWarnings } from "./EvaluationWarnings";
import { formatEvaluationMetric, formatTaskType, selectDisplayMetrics } from "./evaluationPresentation";

export function EvaluationOverview({ summary }: { summary: EvaluationSummary | null }) {
  if (!summary?.available) return <section className="studio-panel evaluation-overview" aria-labelledby="evaluation-overview-title">
    <div className="studio-section-heading"><div><span className="studio-kicker">扩展评估</span><h2 id="evaluation-overview-title">模型评估概览</h2></div><span className="status-pill neutral">不可用</span></div>
    <p className="evaluation-inline-state">该实验没有保存扩展评估数据，基础排行榜和指标仍可查看。</p>
  </section>;
  const model = summary.models.find((item) => item.model_id === summary.best_model_id && item.available) ?? summary.models.find((item) => item.available) ?? null;
  if (!model) return null;
  const metrics = selectDisplayMetrics(model.task_type, model.scalar_metrics);
  const coverage = model.prediction_coverage;
  return <section className="studio-panel evaluation-overview" aria-labelledby="evaluation-overview-title">
    <div className="studio-section-heading"><div><span className="studio-kicker"><Activity size={15}/> 真实验证预测</span><h2 id="evaluation-overview-title">模型评估概览</h2></div><span className={`status-pill ${coverage?.complete_oof ? "success" : "warning"}`}>{model.detail_level === "full" ? "完整" : "轻量"}</span></div>
    <div className="evaluation-facts">
      <div><span>任务类型</span><strong>{formatTaskType(model.task_type)}</strong></div>
      <div><span>最佳模型</span><strong>{modelLabel(summary.best_model_id ?? model.model_id)}</strong></div>
      <div><span>OOF 覆盖率</span><strong>{coverage ? `${coverage.predicted_count} / ${coverage.original_count}` : "未保存"}</strong><small>{coverage?.complete_oof ? <><CheckCircle2 size={13}/> 完整</> : <><AlertTriangle size={13}/> 不完整</>}</small></div>
      <div><span>详情级别</span><strong>{model.detail_level === "full" ? "完整" : "轻量"}</strong></div>
    </div>
    {metrics.length ? <div className="evaluation-metric-grid">{metrics.map((metric) => <div key={metric.key}><span>{metric.label}</span><strong>{formatEvaluationMetric(metric.value)}</strong></div>)}</div> : <p className="evaluation-inline-state">暂无可展示的标量指标。</p>}
    <EvaluationWarnings warnings={model.warning_codes.map((code) => ({ code }))}/>
  </section>;
}
