import { Clock3, FileCheck2, Lock } from "lucide-react";
import type { ExperimentSourceSummary } from "../../types/p0";
import { sourceClass, sourceLabel } from "../setup/setupPresentation";
import { experimentControlModeLabel, experimentDesignRationale, experimentSourceRows } from "./experimentSourcePresentation";

export function ExperimentSourceCard({ source }: { source: ExperimentSourceSummary | null }) {
  if (!source) return null;
  const rows = experimentSourceRows(source);
  return <section className="studio-panel result-source-card" aria-labelledby="result-source-title">
    <div className="studio-section-heading"><div><span className="studio-kicker"><FileCheck2 size={15}/> 实验来源</span><h2 id="result-source-title">已确认实验设计</h2></div><span className="studio-status-pill">版本 {source.revision}</span></div>
    <div className="result-source-identity"><div><span>方案编号</span><strong>{source.plan_id}</strong></div><div><span>实验控制方式</span><strong>{experimentControlModeLabel(source.control_mode)}</strong></div><div><Clock3 size={15}/><span>{formatTime(source.confirmed_at)}</span></div></div>
    <div className="result-source-grid">{rows.map(({ label, value }) => <div key={label}><span>{label}</span><strong>{value || "未设置"}</strong></div>)}</div>
    <ExperimentDesignRationale source={source}/>
    <div className="result-source-provenance"><Lock size={14}/><span>信息来自后端保存的已确认方案快照，未由前端重新推断。</span></div>
  </section>;
}

export function ExperimentDesignRationale({ source }: { source: ExperimentSourceSummary | null }) {
  if (!source) return null;
  const decisions = experimentDesignRationale(source);
  if (!decisions.length) return null;
  return <section className="insight-section design-rationale" aria-labelledby="design-rationale-title"><div className="insight-section-heading"><h3 id="design-rationale-title">实验设计依据</h3><span className="source-badge">来源：实验设计</span></div><div className="design-rationale-list">{decisions.map((item) => <article key={item.field}><div><span>{item.label}</span><strong>{item.display_value || formatValue(item.value)}</strong></div><p>{item.reason}</p><small className={`decision-source ${sourceClass(item.source)}`}>{sourceLabel(item.source)}</small></article>)}</div></section>;
}

function formatTime(value: string) { const date = new Date(value); return Number.isNaN(date.getTime()) ? value : date.toLocaleString("zh-CN", { hour12: false }); }
function formatValue(value: unknown) { if (Array.isArray(value)) return value.join("、"); if (value === null || value === undefined || value === "") return "未设置"; return String(value); }
