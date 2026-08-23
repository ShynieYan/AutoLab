import { Trophy } from "lucide-react";
import type { ReactNode } from "react";

import type { ExperimentRunResult } from "../../types/p0";

type SummaryProps = {
  bestModel: string;
  metric: string;
  score: string;
  statusLabel: string;
  statusValue: string;
  children?: ReactNode;
};

export function ResultSummaryPanel({ bestModel, metric, score, statusLabel, statusValue, children }: SummaryProps) {
  return <section className="studio-panel result-conclusion-card result-summary-panel">
    <div className="studio-section-heading"><div><span className="studio-kicker">结果摘要 · 规则分析</span><h2>实验结论</h2></div><Trophy size={22}/></div>
    <div className="studio-metric-strip">
      <ResultMetric label="主指标最佳模型" value={bestModel}/>
      <ResultMetric label="核心指标" value={metric}/>
      <ResultMetric label="最佳分数" value={score}/>
      <ResultMetric label={statusLabel} value={statusValue}/>
    </div>
    {children}
  </section>;
}

export function ResultRankingTable({ result, modelNames }: { result: ExperimentRunResult; modelNames: Record<string, string> }) {
  return <section className="studio-panel result-overview-ranking">
    <div className="studio-section-heading"><div><span className="studio-kicker">真实训练结果</span><h2>模型排行榜</h2></div></div>
    {result.ranking.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>排名</th><th>模型</th><th>指标</th><th className="numeric-cell">分数</th><th className="numeric-cell">训练耗时</th><th>状态</th></tr></thead><tbody>
      {result.ranking.map((row) => { const isBest = row.model_id === result.best_model; return <tr className={isBest ? "best-model-row" : undefined} key={row.model_id}><td className="numeric-cell">{row.rank}</td><td><strong title={modelNames[row.model_id] ?? row.model_id}>{modelNames[row.model_id] ?? row.model_id}</strong></td><td>{row.metric}</td><td className="numeric-cell">{row.score.toFixed(4)}</td><td className="numeric-cell">{row.fit_time_sec.toFixed(2)} 秒</td><td><span className={`studio-status-pill ${isBest ? "success" : "neutral"}`}>{isBest ? "最佳模型" : "完成"}</span></td></tr>; })}
    </tbody></table></div> : <p className="insight-empty">没有成功完成训练的模型。</p>}
  </section>;
}

function ResultMetric({ label, value }: { label: string; value: string }) {
  return <div className="studio-metric"><span>{label}</span><strong title={value}>{value}</strong></div>;
}
