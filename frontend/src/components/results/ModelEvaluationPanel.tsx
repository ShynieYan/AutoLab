import { RefreshCcw } from "lucide-react";
import type { EvaluationArtifactResponse, EvaluationModelSummary } from "../../types/p0";
import { ClassMetricsTable } from "./ClassMetricsTable";
import { ConfusionMatrixTable } from "./ConfusionMatrixTable";
import { EvaluationWarnings } from "./EvaluationWarnings";
import { formatEvaluationMetric, formatTaskType, selectDisplayMetrics } from "./evaluationPresentation";
import { VisualEvaluation } from "./charts/VisualEvaluation";

type Props = { modelId: string; summary: EvaluationModelSummary | null; response: EvaluationArtifactResponse | null; loading: boolean; error: string | null; onLoad: () => void };

export function ModelEvaluationPanel({ modelId, summary, response, loading, error, onLoad }: Props) {
  const artifact = response?.available ? response.artifact : null;
  const scalarMetrics = artifact?.scalar_metrics ?? summary?.scalar_metrics ?? {};
  const taskType = artifact?.task_type ?? summary?.task_type ?? null;
  const coverage = artifact?.prediction_coverage ?? summary?.prediction_coverage ?? null;
  const metrics = selectDisplayMetrics(taskType, scalarMetrics);
  const warnings = artifact?.warnings ?? summary?.warning_codes.map((code) => ({ code })) ?? [];
  return <section className="model-evaluation-panel" aria-label={`${modelId} 详细评估`}>
    <div className="model-evaluation-heading">
      <div><span className="studio-kicker">模型评估</span><h4>{formatTaskType(taskType)}基础评估</h4></div>
    </div>
    {loading ? <p className="evaluation-inline-state"><RefreshCcw size={15} className="spin"/> 正在加载该模型的详细评估…</p> : null}
    {error ? <div className="studio-alert danger">{error}<button className="text-button" type="button" onClick={onLoad}>重试</button></div> : null}
    {response && !response.available ? <p className="evaluation-inline-state">该模型的详细评估不可用，基础指标和试验信息仍可查看。</p> : null}
    {response?.available && !artifact ? <p className="evaluation-inline-state danger">详细评估记录不完整，当前无法安全展示图表。</p> : null}
    {metrics.length
      ? <div className="evaluation-metric-grid compact">{metrics.map((metric) => <div key={metric.key}><span title={metric.label}>{metric.label}</span><strong>{formatEvaluationMetric(metric.value)}</strong></div>)}</div>
      : !loading ? <p className="evaluation-inline-state">暂无可展示的标量指标。</p> : null}
    {coverage ? <div className="evaluation-coverage"><strong>预测覆盖情况</strong><span>{coverage.predicted_count} / {coverage.original_count}</span><span>{coverage.complete_oof ? "完整 OOF" : `缺失 ${coverage.missing_count}，重复 ${coverage.duplicate_count}`}</span></div> : null}
    <EvaluationWarnings warnings={warnings}/>
    {artifact ? <VisualEvaluation artifact={artifact}/> : null}
    {artifact?.classification ? <div className="evaluation-detail-grid">
      <section className="evaluation-report-section" aria-labelledby={`classification-report-${modelId}`}>
        <h5 id={`classification-report-${modelId}`}>分类报告（逐类别 Precision / Recall / F1）</h5>
        <ClassMetricsTable metrics={artifact.classification.class_metrics}/>
      </section>
      <details className="evaluation-data-table">
        <summary>查看混淆矩阵原始数据</summary>
        <ConfusionMatrixTable artifact={artifact.classification.confusion_matrix}/>
      </details>
    </div> : null}
    {artifact?.regression ? <div className="regression-sample-meta"><h5>回归展示数据</h5><div className="evaluation-facts"><div><span>原始样本数</span><strong>{artifact.regression.sample_metadata.original_count}</strong></div><div><span>展示点数</span><strong>{artifact.regression.sample_metadata.display_count}</strong></div><div><span>是否采样</span><strong>{artifact.regression.sample_metadata.sampled ? "是" : "否"}</strong></div></div><p className="studio-note">残差定义：真实值 − 预测值。</p></div> : null}
  </section>;
}
