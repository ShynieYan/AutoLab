import type { ExperimentRunResult, ModelComparisonRow, ModelComparisonSummary } from "../../types/p0";
import { metricLabel, modelLabel } from "../presentation/displayLabels";
import { chartTheme } from "./charts/chartTheme";

type Props = {
  comparison: ModelComparisonSummary | null;
  result: ExperimentRunResult;
  modelNames: Record<string, string>;
  onOpenModel: (modelId: string) => void;
};

export function ModelComparisonSection({ comparison, result, modelNames, onOpenModel }: Props) {
  if (!comparison) return <section className="studio-panel comparison-legacy-state">
    <div className="studio-section-heading"><div><span className="studio-kicker">模型比较</span><h2>模型排行榜</h2></div><span className="status-pill warning">历史版本</span></div>
    <p className="studio-note">该实验创建于旧版本，模型比较、Fold 分布和模型大小证据不可用；基础排名仍可查看。</p>
    <LegacyRanking result={result} modelNames={modelNames}/>
  </section>;
  const completed = comparison.rows.filter((row) => row.status === "completed");
  const best = completed.find((row) => row.is_best) ?? completed[0] ?? null;
  const runnerUp = completed.find((row) => row.model_id !== best?.model_id) ?? null;
  const gap = best?.primary_score != null && runnerUp?.primary_score != null
    ? Math.abs(best.primary_score - runnerUp.primary_score) : null;
  return <div className="model-comparison-stack">
    <section className="studio-panel benchmark-summary" aria-labelledby="benchmark-summary-title">
      <div className="studio-section-heading"><div><span className="studio-kicker">模型比较</span><h2 id="benchmark-summary-title">最佳模型摘要</h2></div><span className="status-pill success">已完成</span></div>
      {best ? <>
        <div className="studio-metric-strip comparison-benchmark-strip">
          <ComparisonMetric label="最佳模型" value={best.display_name}/>
          <ComparisonMetric label={metricLabel(comparison.primary_metric)} value={numberLabel(best.primary_score)}/>
          <ComparisonMetric label="领先第二名" value={gap == null ? "不可比较" : numberLabel(gap)}/>
          <ComparisonMetric label="训练耗时" value={durationLabel(best.fit_time_sec)}/>
          <ComparisonMetric label="推理耗时 P50" value={latencyLabel(best)}/>
          <ComparisonMetric label="序列化模型大小" value={sizeLabel(best.model_size_kb)}/>
          <ComparisonMetric label="Fold 稳定性" value={stabilityLabel(best)}/>
        </div>
        <p className="studio-note">最佳模型沿用本次运行的主指标排序结果；耗时、模型大小和 Fold 波动仅用于判断取舍，不参与排名。</p>
      </> : <p className="studio-note">本次运行没有成功模型。</p>}
    </section>
    <section className="studio-panel results-ranking-panel" aria-labelledby="comparison-ranking-title">
      <div className="studio-section-heading"><div><span className="studio-kicker">真实训练结果</span><h2 id="comparison-ranking-title">模型排行榜</h2></div><span>{completed.length} 个成功模型</span></div>
      <div className="table-wrap studio-table-card evaluation-ranking"><table><thead><tr><th>排名</th><th>模型</th><th>主指标</th><th className="numeric-cell">分数</th><th className="numeric-cell">训练耗时</th><th className="numeric-cell">推理耗时 P50</th><th className="numeric-cell">模型大小</th><th>状态 / 详情</th></tr></thead><tbody>
        {comparison.rows.map((row) => <tr className={row.is_best ? "best-model-row" : row.status === "failed" ? "failed-model-row" : undefined} key={row.model_id}>
          <td className="numeric-cell">{row.rank ?? "—"}</td>
          <td><strong title={row.display_name}>{row.display_name}</strong><small>{modelTypeLabel(row.model_type)}</small></td>
          <td>{metricLabel(row.primary_metric)}</td>
          <td className="numeric-cell">{numberLabel(row.primary_score)}</td>
          <td className="numeric-cell">{durationLabel(row.fit_time_sec)}</td>
          <td className="numeric-cell">{latencyLabel(row)}</td>
          <td className="numeric-cell">{sizeLabel(row.model_size_kb)}</td>
          <td>{row.status === "completed" ? <button className="model-detail-link" type="button" onClick={() => onOpenModel(row.model_id)}>{row.is_best ? "最佳模型" : "查看详情"}</button> : <span className="studio-status-pill danger" title={row.error ?? "训练失败"}>训练失败</span>}</td>
        </tr>)}
      </tbody></table></div>
    </section>
    <PerformanceMetricChart comparison={comparison}/>
    <div className="comparison-chart-grid">
      <PerformanceTimeChart comparison={comparison}/>
      <FoldDistributionChart comparison={comparison}/>
    </div>
    {comparison.generation_failures.length ? <section className="studio-panel comparison-limitations"><h3>评估证据生成失败</h3><ul>{comparison.generation_failures.map((item, index) => <li key={`${item.model_id}-${index}`}>{modelLabel(item.model_id)}：{item.message}</li>)}</ul></section> : null}
    {comparison.limitations.length ? <section className="studio-panel comparison-limitations"><h3>证据说明</h3><ul>{comparison.limitations.map((item) => <li key={item}>{item}</li>)}</ul></section> : null}
  </div>;
}

export function PerformanceMetricChart({ comparison }: { comparison: ModelComparisonSummary }) {
  const rows = comparison.rows.filter((row) => row.status === "completed" && finite(row.primary_score));
  if (!rows.length) return <section className="studio-panel comparison-chart-panel"><ChartHeading title="模型性能对比"/><p className="evaluation-inline-state">缺少可用的主指标分数。</p></section>;
  const width = Math.max(720, rows.length * 128 + 96), height = 340;
  const left = 68, right = 28, top = 50, bottom = 54, plotWidth = width - left - right, plotHeight = height - top - bottom;
  const scores = rows.map((row) => row.primary_score as number);
  const observedMin = Math.min(...scores), observedMax = Math.max(...scores);
  const domain: [number, number] = observedMin >= 0
    ? [0, observedMax > 0 ? observedMax * 1.12 : 1]
    : [Math.min(observedMin * 1.12, 0), Math.max(observedMax * 1.12, 0) || 1];
  const y = (value: number) => top + (domain[1] - value) / (domain[1] - domain[0]) * plotHeight;
  const zeroY = y(0), slotWidth = plotWidth / rows.length, barWidth = Math.min(80, Math.max(48, slotWidth * .56));
  return <section className="studio-panel comparison-chart-panel performance-metric-panel" aria-labelledby="performance-metric-title">
    <ChartHeading id="performance-metric-title" title="模型性能对比" subtitle={`${metricLabel(comparison.primary_metric)} · ${comparison.metric_direction === "maximize" ? "越高越好" : "越低越好"}`}/>
    <div className="comparison-svg-wrap"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`各模型${metricLabel(comparison.primary_metric)}纵向柱形图`}>
      {[domain[1], (domain[0] + domain[1]) / 2, domain[0]].map((tick) => <g key={tick}><line className="comparison-grid-line" x1={left} y1={y(tick)} x2={left + plotWidth} y2={y(tick)}/><text className="comparison-tick end" x={left - 10} y={y(tick) + 4}>{tick.toFixed(2)}</text></g>)}
      <line className="comparison-axis" x1={left} y1={top} x2={left} y2={top + plotHeight}/>
      <line className="comparison-axis" x1={left} y1={zeroY} x2={left + plotWidth} y2={zeroY}/>
      <text className="comparison-axis-label" x={16} y={top + plotHeight / 2} transform={`rotate(-90 16 ${top + plotHeight / 2})`}>{metricLabel(comparison.primary_metric)}</text>
      {rows.map((row, index) => { const score = row.primary_score as number; const centerX = left + slotWidth * (index + .5); const scoreY = y(score); const barY = Math.min(zeroY, scoreY); const barHeight = Math.max(2, Math.abs(scoreY - zeroY)); const valueY = score >= 0 ? barY - 9 : Math.min(top + plotHeight - 5, barY + barHeight + 18); return <g key={row.model_id} tabIndex={0} aria-label={`${row.display_name}，${metricLabel(row.primary_metric)} ${numberLabel(row.primary_score)}`}>
        <title>{`${row.display_name}\n${metricLabel(row.primary_metric)} ${numberLabel(row.primary_score)}`}</title>
        <rect className={row.is_best ? "comparison-metric-bar best" : "comparison-metric-bar"} x={centerX - barWidth / 2} y={barY} width={barWidth} height={barHeight} rx={5}/>
        <text className="comparison-bar-value" x={centerX} y={valueY}>{numberLabel(row.primary_score)}</text>
        <text className="comparison-bar-model-label" x={centerX} y={top + plotHeight + 24}>{truncate(row.display_name, 12)}</text>
      </g>; })}
    </svg></div>
  </section>;
}

export function PerformanceTimeChart({ comparison }: { comparison: ModelComparisonSummary }) {
  const rows = comparison.rows.filter((row) => row.status === "completed" && finite(row.primary_score) && finite(row.fit_time_sec));
  if (!rows.length) return <section className="studio-panel comparison-chart-panel"><ChartHeading title="性能—训练耗时"/><p className="evaluation-inline-state">缺少可用的分数或训练耗时记录。</p></section>;
  const width = 720, height = 300, left = 62, top = 24, plotWidth = 620, plotHeight = 220;
  const times = rows.map((row) => row.fit_time_sec as number), scores = rows.map((row) => row.primary_score as number);
  const timeDomain = nonNegativePaddedDomain(times), scoreDomain = paddedDomain(scores);
  const x = (value: number) => left + (value - timeDomain[0]) / (timeDomain[1] - timeDomain[0]) * plotWidth;
  const y = (value: number) => comparison.metric_direction === "maximize"
    ? top + plotHeight - (value - scoreDomain[0]) / (scoreDomain[1] - scoreDomain[0]) * plotHeight
    : top + (value - scoreDomain[0]) / (scoreDomain[1] - scoreDomain[0]) * plotHeight;
  return <section className="studio-panel comparison-chart-panel" aria-labelledby="performance-time-title">
    <ChartHeading id="performance-time-title" title="性能—训练耗时" subtitle={`${metricLabel(comparison.primary_metric)} · ${comparison.metric_direction === "maximize" ? "越高越好" : "越低越好"}`}/>
    <div className="comparison-svg-wrap"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="各模型主指标分数与训练耗时散点图">
      <line className="comparison-axis" x1={left} y1={top + plotHeight} x2={left + plotWidth} y2={top + plotHeight}/><line className="comparison-axis" x1={left} y1={top} x2={left} y2={top + plotHeight}/>
      <text className="comparison-axis-label" x={left + plotWidth / 2} y={height - 12}>训练耗时（秒）</text>
      <text className="comparison-axis-label" x={16} y={top + plotHeight / 2} transform={`rotate(-90 16 ${top + plotHeight / 2})`}>{metricLabel(comparison.primary_metric)}</text>
      <text className="comparison-tick" x={left} y={top + plotHeight + 18}>{timeDomain[0].toFixed(2)}</text><text className="comparison-tick end" x={left + plotWidth} y={top + plotHeight + 18}>{timeDomain[1].toFixed(2)}</text>
      {rows.map((row, index) => { const pointX = x(row.fit_time_sec as number); const pointY = y(row.primary_score as number); const alignLeft = pointX > left + plotWidth * .72; const labelX = pointX + (alignLeft ? -9 : 9); const color = chartTheme.colors.categorical[index % chartTheme.colors.categorical.length]; return <g key={row.model_id} tabIndex={0} aria-label={`${row.display_name}，分数 ${numberLabel(row.primary_score)}，训练耗时 ${durationLabel(row.fit_time_sec)}，推理耗时 ${latencyLabel(row)}`}>
        <title>{`${row.display_name}\n${metricLabel(row.primary_metric)} ${numberLabel(row.primary_score)}\n训练耗时 ${durationLabel(row.fit_time_sec)}\n推理耗时 P50 ${latencyLabel(row)}`}</title>
        <circle className="comparison-point" style={{ fill: color }} cx={pointX} cy={pointY} r={row.is_best ? 8 : 6}/>
        <text className="comparison-point-time" x={labelX} y={pointY - 9} textAnchor={alignLeft ? "end" : "start"}>{durationLabel(row.fit_time_sec)}</text>
      </g>; })}
    </svg></div>
    <div className="comparison-model-legend" aria-label="模型颜色图例">
      {rows.map((row, index) => <span className="comparison-model-legend-item" key={row.model_id} title={row.display_name}>
        <i style={{ backgroundColor: chartTheme.colors.categorical[index % chartTheme.colors.categorical.length] }}/>
        <span>{row.display_name}</span>
      </span>)}
    </div>
  </section>;
}

export function FoldDistributionChart({ comparison }: { comparison: ModelComparisonSummary }) {
  const rows = comparison.rows.filter((row) => row.status === "completed" && row.fold_stability?.scores.length);
  const allScores = rows.flatMap((row) => row.fold_stability?.scores ?? []);
  if (!rows.length || allScores.length < 2) return <section className="studio-panel comparison-chart-panel"><ChartHeading title="Fold 分数分布"/><p className="evaluation-inline-state">有效 Fold 分数不足，无法展示稳定性分布。</p></section>;
  const width = 720, rowHeight = 42, left = 190, right = 32, top = 30, height = Math.max(210, top + rows.length * rowHeight + 42);
  const domain = paddedDomain(allScores), plotWidth = width - left - right;
  const x = (value: number) => left + (value - domain[0]) / (domain[1] - domain[0]) * plotWidth;
  return <section className="studio-panel comparison-chart-panel" aria-labelledby="fold-distribution-title">
    <ChartHeading id="fold-distribution-title" title="Fold 分数分布" subtitle="每个圆点代表一个交叉验证 Fold 的验证集得分，竖线表示 Fold 平均值。"/>
    <div className="comparison-svg-wrap"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="各模型交叉验证 Fold 分数分布">
      {rows.map((row, rowIndex) => { const stability = row.fold_stability!; const cy = top + rowIndex * rowHeight; return <g key={row.model_id}>
        <text className="fold-model-label" x={left - 14} y={cy + 4}>{truncate(row.display_name, 20)}</text>
        <line className="fold-track" x1={left} y1={cy} x2={left + plotWidth} y2={cy}/>
        {stability.scores.map((score, index) => <circle key={index} className={row.is_best ? "fold-point best" : "fold-point"} cx={x(score)} cy={cy + duplicateOffset(stability.scores, score, index)} r={5}><title>{`${row.display_name} · Fold ${index + 1} · ${numberLabel(score)}`}</title></circle>)}
        {stability.mean != null ? <line className="fold-mean" x1={x(stability.mean)} y1={cy - 11} x2={x(stability.mean)} y2={cy + 11}><title>{`Mean ${numberLabel(stability.mean)} · Std ${numberLabel(stability.std)}`}</title></line> : null}
      </g>; })}
      <text className="comparison-tick" x={left} y={height - 12}>{domain[0].toFixed(3)}</text><text className="comparison-tick end" x={left + plotWidth} y={height - 12}>{domain[1].toFixed(3)}</text>
    </svg></div>
    <p className="studio-note fold-metric-note">排行榜主指标为各 Fold 得分平均值；单模型标量指标基于合并后的 OOF 预测计算，两者可能不同。</p>
    <details className="fold-data-disclosure"><summary>查看 Fold 原始数据</summary><div className="table-wrap fold-raw-table"><table><thead><tr><th>模型</th><th>Fold Scores</th><th>Mean ± Std</th></tr></thead><tbody>{rows.map((row) => <tr key={row.model_id}><td>{row.display_name}</td><td><div className="fold-raw-scores">{row.fold_stability!.scores.map((score, index) => <span key={index}>F{index + 1} {foldTableNumberLabel(score)}</span>)}</div></td><td className="numeric-cell fold-summary-cell">{foldTableNumberLabel(row.fold_stability!.mean)} ± {foldTableNumberLabel(row.fold_stability!.std)}</td></tr>)}</tbody></table></div></details>
  </section>;
}

function LegacyRanking({ result, modelNames }: { result: ExperimentRunResult; modelNames: Record<string, string> }) { return <div className="table-wrap studio-table-card"><table><thead><tr><th>排名</th><th>模型</th><th>指标</th><th>分数</th><th>训练耗时</th></tr></thead><tbody>{result.ranking.map((row) => <tr key={row.model_id}><td>{row.rank}</td><td>{modelLabel(row.model_id, modelNames)}</td><td>{metricLabel(row.metric)}</td><td>{numberLabel(row.score)}</td><td>{durationLabel(row.fit_time_sec)}</td></tr>)}</tbody></table></div>; }
function ChartHeading({ id, title, subtitle }: { id?: string; title: string; subtitle?: string }) { return <div className="visual-evaluation-heading"><div><span className="studio-kicker">比较图表</span><h3 id={id}>{title}</h3></div>{subtitle ? <span>{subtitle}</span> : null}</div>; }
function ComparisonMetric({ label, value }: { label: string; value: string }) { return <div className="studio-metric"><span>{label}</span><strong title={value}>{value}</strong></div>; }
function finite(value: number | null): value is number { return typeof value === "number" && Number.isFinite(value); }
function paddedDomain(values: number[]): [number, number] { const min = Math.min(...values), max = Math.max(...values), span = max - min || Math.max(Math.abs(max) * 0.1, 1); return [min - span * 0.08, max + span * 0.08]; }
function nonNegativePaddedDomain(values: number[]): [number, number] { const [low, high] = paddedDomain(values); return [Math.max(0, low), Math.max(high, Math.max(0, low) + 1e-9)]; }
function numberLabel(value: number | null) { return finite(value) ? value.toFixed(4) : "未记录"; }
function foldTableNumberLabel(value: number | null) { return finite(value) ? value.toFixed(2) : "未记录"; }
function durationLabel(value: number | null) { return finite(value) ? `${value.toFixed(2)} 秒` : "未记录"; }
function latencyLabel(row: Pick<ModelComparisonRow, "inference_status" | "inference_latency_median_ms">) { return row.inference_status === "available" && finite(row.inference_latency_median_ms) ? `${row.inference_latency_median_ms.toFixed(3)} ms` : "不可用"; }
function sizeLabel(value: number | null) { return finite(value) ? `${Math.round(value)} KB` : "未记录"; }
function stabilityLabel(row: ModelComparisonRow) { return row.fold_stability?.status === "available" ? `Std ${numberLabel(row.fold_stability.std)}` : "不可用"; }
function modelTypeLabel(value: string) { return ({ linear: "线性模型", tree: "决策树", ensemble: "集成模型", kernel: "核方法", neighbor: "近邻模型", bayesian: "贝叶斯模型", boosting: "提升模型" } as Record<string, string>)[value] ?? value; }
function truncate(value: string, length: number) { return value.length > length ? `${value.slice(0, length - 1)}…` : value; }
function duplicateOffset(scores: number[], score: number, index: number) { const duplicates = scores.map((value, position) => ({ value, position })).filter((item) => item.value === score); if (duplicates.length < 2) return 0; const order = duplicates.findIndex((item) => item.position === index); return (order - (duplicates.length - 1) / 2) * 8; }
