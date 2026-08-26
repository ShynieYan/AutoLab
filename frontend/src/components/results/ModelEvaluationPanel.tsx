import { RefreshCcw } from "lucide-react";
import type { EvaluationArtifactResponse, EvaluationModelSummary, FoldStabilityArtifact, ModelResourceArtifact } from "../../types/p0";
import { ClassMetricsTable } from "./ClassMetricsTable";
import { ConfusionMatrixTable } from "./ConfusionMatrixTable";
import { EvaluationWarnings } from "./EvaluationWarnings";
import { metricLabel } from "../presentation/displayLabels";
import { formatEvaluationMetric, formatTaskType } from "./evaluationPresentation";
import { VisualEvaluation } from "./charts/VisualEvaluation";
import { ConfusionMatrixHeatmap } from "./charts/ConfusionMatrixHeatmap";
import { ChartFrame } from "./charts/ChartFrame";
import { LearningCurveChart, PermutationImportanceChart } from "./charts/ModelDiagnostics";

type Props = { modelId: string; isBest?: boolean; summary: EvaluationModelSummary | null; response: EvaluationArtifactResponse | null; loading: boolean; error: string | null; onLoad: () => void };

export function ModelEvaluationPanel({ modelId, isBest = false, summary, response, loading, error, onLoad }: Props) {
  const artifact = response?.available ? response.artifact : null;
  const scalarMetrics = artifact?.scalar_metrics ?? summary?.scalar_metrics ?? {};
  const taskType = artifact?.task_type ?? summary?.task_type ?? null;
  const coverage = artifact?.prediction_coverage ?? summary?.prediction_coverage ?? null;
  const warnings = artifact?.warnings ?? summary?.warning_codes.map((code) => ({ code })) ?? [];
  const overview = artifact ? overviewFacts(artifact.primary_metric, taskType, scalarMetrics, artifact.resources, artifact.fold_stability) : [];
  return <section className="model-evaluation-panel" aria-label={`${modelId} 详细评估`}>
    <div className="model-evaluation-heading">
      <div><span className="studio-kicker">模型评估</span><h4>{formatTaskType(taskType)}基础评估</h4></div>
    </div>
    {loading ? <p className="evaluation-inline-state"><RefreshCcw size={15} className="spin"/> 正在加载该模型的详细评估…</p> : null}
    {error ? <div className="studio-alert danger">{error}<button className="text-button" type="button" onClick={onLoad}>重试</button></div> : null}
    {response && !response.available ? <p className="evaluation-inline-state">该模型的详细评估不可用，基础指标和试验信息仍可查看。</p> : null}
    {response?.available && !artifact ? <p className="evaluation-inline-state danger">详细评估记录不完整，当前无法安全展示图表。</p> : null}
    {overview.length
      ? <div className="evaluation-metric-grid compact model-overview-grid">{overview.map((item) => <div key={item.label}><span title={item.label}>{item.label}</span><strong>{item.value}</strong></div>)}</div>
      : !loading ? <p className="evaluation-inline-state">暂无可展示的标量指标。</p> : null}
    {coverage ? <div className="evaluation-coverage"><strong>OOF 预测覆盖</strong><span>{coverage.predicted_count} / {coverage.original_count}</span><span>{coverage.complete_oof ? "完整" : `缺失 ${coverage.missing_count}，重复 ${coverage.duplicate_count}`}</span></div> : null}
    <EvaluationWarnings warnings={warnings}/>
    {artifact?.classification ? <div className="evaluation-detail-grid">
      <section className="classification-validation-section" aria-labelledby={`classification-validation-${modelId}`}>
        <div className="evaluation-section-heading"><h5 id={`classification-validation-${modelId}`}>验证表现</h5></div>
        <div className="classification-validation-grid">
          <div className="validation-performance-column validation-confusion-column"><ConfusionMatrixHeatmap artifact={artifact.classification.confusion_matrix}/></div>
          <div className="validation-performance-column evaluation-report-section">
            <ChartFrame title="分类报告" description="" className="classification-report-chart">
              <ClassMetricsTable metrics={artifact.classification.class_metrics}/>
            </ChartFrame>
          </div>
        </div>
      </section>
      <VisualEvaluation artifact={artifact}/>
      <details className="evaluation-data-table">
        <summary>查看混淆矩阵原始数据</summary>
        <ConfusionMatrixTable artifact={artifact.classification.confusion_matrix}/>
      </details>
    </div> : null}
    {artifact?.regression ? <div className="regression-sample-meta"><h5>回归展示数据</h5><div className="evaluation-facts"><div><span>原始样本数</span><strong>{artifact.regression.sample_metadata.original_count}</strong></div><div><span>展示点数</span><strong>{artifact.regression.sample_metadata.display_count}</strong></div><div><span>是否采样</span><strong>{artifact.regression.sample_metadata.sampled ? "是" : "否"}</strong></div></div><p className="studio-note">残差定义：真实值 − 预测值。</p></div> : null}
    {artifact?.residual_summary ? <section className="residual-summary" aria-labelledby={`residual-summary-${modelId}`}><h5 id={`residual-summary-${modelId}`}>Residual Summary</h5><div className="evaluation-facts"><div><span>Mean</span><strong>{formatEvaluationMetric(artifact.residual_summary.mean)}</strong></div><div><span>Std</span><strong>{formatEvaluationMetric(artifact.residual_summary.std)}</strong></div><div><span>Median</span><strong>{formatEvaluationMetric(artifact.residual_summary.median)}</strong></div><div><span>P05 / P95</span><strong>{formatEvaluationMetric(artifact.residual_summary.p05)} / {formatEvaluationMetric(artifact.residual_summary.p95)}</strong></div></div></section> : null}
    {artifact?.regression ? <VisualEvaluation artifact={artifact}/> : null}
    {isBest && artifact ? <section className="model-diagnostics" aria-label="最佳模型高级诊断"><LearningCurveChart curve={artifact.learning_curve}/><PermutationImportanceChart artifact={artifact.permutation_importance}/></section> : null}
    {!isBest && artifact ? <p className="studio-note">为控制运行耗时和 Artifact 大小，本次仅为最佳模型生成学习曲线与排列特征重要性。</p> : null}
    {artifact ? <details className="model-technical-disclosure"><summary>查看验证与诊断技术信息</summary><div className="model-technical-content">
      <p><strong>排名口径：</strong>排行榜主指标为各 Fold 得分平均值；这里的标量指标基于合并后的 OOF 预测计算，两者可能不同。</p>
      {artifact.fold_stability?.scores.length ? <div className="fold-score-chips" aria-label="Fold 原始分数">{artifact.fold_stability.scores.map((score, index) => <span key={index}>Fold {index + 1}：{formatEvaluationMetric(score)}</span>)}</div> : <p>未保存 Fold 原始分数。</p>}
      <p><strong>搜索与评估总耗时：</strong>{artifact.resources?.search_evaluation_time_sec != null ? `${artifact.resources.search_evaluation_time_sec.toFixed(3)} 秒` : "历史版本未记录"}</p>
      <p><strong>推理基准：</strong>{artifact.resources?.inference_status === "available" ? `${artifact.resources.inference_benchmark_samples} 条样本，${artifact.resources.inference_benchmark_repeats} 次重复，P95 ${artifact.resources.inference_latency_p95_ms?.toFixed(3)} ms` : artifact.resources?.inference_unavailable_reason ?? "未生成"}</p>
    </div></details> : null}
  </section>;
}

function overviewFacts(primaryMetric: string, taskType: string | null, metrics: Record<string, number | null>, resources: ModelResourceArtifact | null | undefined, fold: FoldStabilityArtifact | null | undefined) {
  const values: Array<{ label: string; value: string }> = [];
  const addMetric = (key: string, label = metricLabel(key)) => { const value = metrics[key]; if (typeof value === "number" && Number.isFinite(value)) values.push({ label, value: formatEvaluationMetric(value) }); };
  addMetric(primaryMetric, `${metricLabel(primaryMetric)}（OOF）`);
  if (taskType?.includes("classification")) { for (const key of ["accuracy", "roc_auc", "pr_auc"]) if (key !== primaryMetric) addMetric(key); }
  else { for (const key of ["mae", "rmse", "r2"]) if (key !== primaryMetric) addMetric(key); }
  values.push(
    { label: "训练耗时", value: resources?.fit_time_sec != null ? `${resources.fit_time_sec.toFixed(2)} 秒` : "未记录" },
    { label: "推理耗时 P50", value: resources?.inference_status === "available" && resources.inference_latency_median_ms != null ? `${resources.inference_latency_median_ms.toFixed(3)} ms` : "不可用" },
    { label: "模型大小", value: resources?.serialized_size_kb != null ? `${resources.serialized_size_kb} KB` : "未记录" },
    { label: "交叉验证均值 ± 波动", value: fold?.mean != null && fold?.std != null ? `${formatEvaluationMetric(fold.mean)} ± ${formatEvaluationMetric(fold.std)}` : "未记录" },
  );
  return values;
}
