import type { LearningCurveArtifact, PermutationImportanceArtifact } from "../../../types/p0";
import { metricLabel } from "../../presentation/displayLabels";
import { topPermutationItems } from "../evaluationPresentation";
import { ChartFrame } from "./ChartFrame";

const boundedScoreMetrics = new Set([
  "accuracy", "precision", "recall", "f1", "macro_precision", "macro_recall",
  "macro_f1", "micro_f1", "weighted_f1", "roc_auc", "pr_auc"
]);

export function LearningCurveChart({ curve }: { curve: LearningCurveArtifact | null | undefined }) {
  if (!curve || curve.status !== "available" || curve.points.length < 2) return <DiagnosticState title="学习曲线" status={curve?.status} reason={curve?.unavailable_reason}/>;
  const width = 720, height = 360, left = 72, top = 28, plotWidth = 612, plotHeight = 220;
  const scores = curve.points.flatMap((point) => [point.train_score, point.validation_score]);
  const [low, high] = learningCurveDomain(scores, boundedScoreMetrics.has(curve.metric));
  const ticks = Array.from({ length: 5 }, (_, index) => high - (high - low) * index / 4);
  const displayMetric = metricLabel(curve.metric);
  const x = (fraction: number) => left + fraction * plotWidth;
  const y = (score: number) => top + plotHeight - (score - low) / (high - low) * plotHeight;
  const trainPath = curve.points.map((point, index) => `${index ? "L" : "M"}${x(point.train_fraction)},${y(point.train_score)}`).join(" ");
  const validationPath = curve.points.map((point, index) => `${index ? "L" : "M"}${x(point.train_fraction)},${y(point.validation_score)}`).join(" ");
  return <ChartFrame title="学习曲线" description="训练数据量增加时的训练集 / 验证集分数；不参与模型排名。" wide className="diagnostic-chart learning-curve-chart" metadata={<span className="diagnostic-meta"><strong>指标：{displayMetric}</strong><small>诊断耗时：{curve.diagnostic_time_sec.toFixed(2)} 秒</small></span>} footer={curve.missing_reasons.length ? <details className="fold-data-disclosure"><summary>查看缺失采样点说明</summary><ul>{curve.missing_reasons.map((reason, index) => <li key={`${reason}-${index}`}>{reason}</li>)}</ul></details> : null}>
    <div className="comparison-svg-wrap"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${displayMetric} 训练分数和验证分数学习曲线`}>
      {ticks.map((tick) => <g key={tick}>
        <line className="comparison-grid-line" x1={left} y1={y(tick)} x2={left + plotWidth} y2={y(tick)}/>
        <text className="comparison-tick end" x={left - 10} y={y(tick) + 4}>{scoreTickLabel(tick, high - low)}</text>
      </g>)}
      <line className="comparison-axis" x1={left} y1={top + plotHeight} x2={left + plotWidth} y2={top + plotHeight}/><line className="comparison-axis" x1={left} y1={top} x2={left} y2={top + plotHeight}/>
      <path className="learning-line train" d={trainPath}/><path className="learning-line validation" d={validationPath}/>
      {curve.points.map((point) => <g key={point.train_fraction}>
        <circle className="learning-point train" cx={x(point.train_fraction)} cy={y(point.train_score)} r={5}><title>{learningPointTitle(point, displayMetric)}</title></circle>
        <circle className="learning-point validation" cx={x(point.train_fraction)} cy={y(point.validation_score)} r={5}><title>{learningPointTitle(point, displayMetric)}</title></circle>
        <text className="comparison-tick center" x={x(point.train_fraction)} y={top + plotHeight + 20}>{Math.round(point.train_fraction * 100)}%</text>
      </g>)}
      <text className="comparison-axis-label" x={left + plotWidth / 2} y={286}>训练数据比例</text>
      <text className="comparison-axis-label learning-y-axis-label" transform={`translate(16 ${top + plotHeight / 2}) rotate(-90)`}>{displayMetric}</text>
      <g className="diagnostic-legend"><circle className="learning-point train" cx={left + 10} cy={334} r={4}/><text x={left + 20} y={338}>训练集分数</text><circle className="learning-point validation" cx={left + 150} cy={334} r={4}/><text x={left + 160} y={338}>验证集分数</text></g>
    </svg></div>
  </ChartFrame>;
}

function learningCurveDomain(scores: number[], bounded: boolean): [number, number] {
  const min = Math.min(...scores), max = Math.max(...scores);
  const observedSpan = max - min;
  if (bounded) {
    const targetSpan = Math.max(observedSpan * 1.2, 0.1);
    const midpoint = (min + max) / 2;
    let low = Math.max(0, midpoint - targetSpan / 2);
    let high = Math.min(1, midpoint + targetSpan / 2);
    if (high - low < targetSpan) {
      if (low === 0) high = Math.min(1, targetSpan);
      else if (high === 1) low = Math.max(0, 1 - targetSpan);
    }
    return [low, high];
  }
  const span = observedSpan || Math.max(Math.abs(max) * 0.1, 1);
  return [min - span * 0.08, max + span * 0.08];
}

function scoreTickLabel(value: number, span: number): string {
  return value.toFixed(span < 0.2 ? 3 : 2);
}

function learningPointTitle(point: LearningCurveArtifact["points"][number], metric: string) {
  return `训练数据 ${Math.round(point.train_fraction * 100)}% · ${point.train_size} 条样本\n训练集 ${metric} ${point.train_score.toFixed(4)}\n验证集 ${metric} ${point.validation_score.toFixed(4)}`;
}

export function PermutationImportanceChart({ artifact }: { artifact: PermutationImportanceArtifact | null | undefined }) {
  if (!artifact || artifact.status !== "available" || !artifact.items.length) return <DiagnosticState title="排列特征重要性" status={artifact?.status} reason={artifact?.unavailable_reason}/>;
  const items = topPermutationItems(artifact.items), max = Math.max(...items.map((item) => Math.abs(item.importance_mean)), 1e-12);
  return <ChartFrame title="排列特征重要性 · Top 15" description="按打乱字段后的主指标变化排序。" wide className="diagnostic-chart importance-chart" metadata={<span>{artifact.evaluated_folds} Fold · {artifact.n_repeats} 次重复</span>} footer={<><p className="studio-note">排列特征重要性表示打乱该字段后模型性能的变化，不代表因果关系；高度相关字段可能分摊重要性。</p>{artifact.limitations.filter((item) => !item.includes("不代表因果关系")).map((item) => <p className="studio-note" key={item}>{item}</p>)}<details className="fold-data-disclosure"><summary>查看完整结构化重要性数据</summary><div className="table-wrap"><table><thead><tr><th>Rank</th><th>字段</th><th>Mean</th><th>Std</th></tr></thead><tbody>{artifact.items.map((item) => <tr key={item.feature_name}><td>{item.rank}</td><td>{item.feature_name}</td><td>{item.importance_mean.toFixed(6)}</td><td>{item.importance_std.toFixed(6)}</td></tr>)}</tbody></table></div></details></>}>
    <div className="importance-list" role="img" aria-label="排列特征重要性前十五个字段">
      {items.map((item) => <div className="importance-row" key={item.feature_name} title={`${item.feature_name}: ${item.importance_mean.toFixed(6)} ± ${item.importance_std.toFixed(6)}`}>
        <span className="importance-rank">{item.rank}</span><strong>{item.feature_name}</strong><div className="importance-track"><span style={{ width: `${Math.max(2, Math.abs(item.importance_mean) / max * 100)}%` }}/></div><span className="importance-value">{item.importance_mean.toFixed(4)} ± {item.importance_std.toFixed(4)}</span>
      </div>)}
    </div>
  </ChartFrame>;
}


function DiagnosticState({ title, status, reason }: { title: string; status?: string; reason?: string | null }) {
  const historical = !status;
  const label = historical ? "旧版本未记录" : status === "not_generated" ? "未生成" : status === "generation_failed" ? "生成失败" : status === "not_applicable" ? "不适用" : "不可用";
  return <section className="evaluation-chart wide diagnostic-chart diagnostic-unavailable"><figcaption><div><span className="studio-kicker">高级诊断</span><h6>{title}</h6></div><span>{label}</span></figcaption><p className="evaluation-inline-state">{historical ? "该实验创建于旧版本，此项评估数据不可用。" : diagnosticReason(reason, status)}</p></section>;
}

function diagnosticReason(reason?: string | null, status?: string) {
  const known: Record<string, string> = {
    not_requested_for_this_model: "为控制计算开销，本次仅对最佳模型生成该诊断。",
    multiclass_roc_pr_not_supported: "当前版本暂不生成多分类 ROC / PR 曲线。",
  };
  if (reason) return known[reason] ?? `原因：${reason}`;
  return status === "not_applicable" ? "此诊断不适用于当前任务。" : "本次运行未生成该诊断。";
}
