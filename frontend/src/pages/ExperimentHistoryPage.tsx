import { ArrowRight, GitCompareArrows, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import { compareExperiments, getExperimentHistory } from "../api/client";
import type { ExperimentDetailTab } from "./ExperimentDetailPage";
import type { ExperimentComparisonResponse, ExperimentHistoryItem } from "../types/p0";

type Props = { navigate: (page: PageKey) => void; openExperiment: (runId: string, tab?: ExperimentDetailTab) => void };

export function ExperimentHistoryPage({ openExperiment }: Props) {
  const search = new URLSearchParams(globalThis.location?.search ?? "");
  const [items, setItems] = useState<ExperimentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState(search.get("status") ?? "");
  const [controlMode, setControlMode] = useState(search.get("control_mode") ?? "");
  const [sort, setSort] = useState("created_desc");
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ExperimentComparisonResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(nextPage = page) {
    setLoading(true); setError(null);
    try {
      const response = await getExperimentHistory({ query, status, sort, page: nextPage, page_size: 20 });
      setItems(controlMode ? response.items.filter((item) => controlMode === "agent" ? item.control_mode === "ai_auto" : item.control_mode === controlMode) : response.items);
      setTotal(response.total); setPage(response.page);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "实验中心加载失败"); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(1); }, [status]);
  useEffect(() => {
    const syncStatusFromLocation = () => {
      setStatus(new URLSearchParams(globalThis.location.search).get("status") ?? "");
      setPage(1);
    };
    globalThis.addEventListener("autolab:history-filter", syncStatusFromLocation);
    return () => globalThis.removeEventListener("autolab:history-filter", syncStatusFromLocation);
  }, []);

  function toggle(runId: string) { setSelected((current) => current.includes(runId) ? current.filter((item) => item !== runId) : current.length < 2 ? [...current, runId] : [current[1], runId]); }
  async function compare() {
    if (selected.length !== 2) return;
    setError(null);
    try { setComparison(await compareExperiments(selected[0], selected[1])); } catch (reason) { setError(reason instanceof Error ? reason.message : "实验对比失败"); }
  }
  const pageCount = Math.max(1, Math.ceil(total / 20));

  return <div className="studio-page history-page">
    <header className="studio-page-header"><div><span className="studio-kicker">统一实验入口</span><h1>实验中心</h1><p>按状态查询、比较并进入统一实验详情；历史实验不会从这里直接重新运行。</p></div><button className="secondary-button" onClick={() => void load()}><RefreshCw size={16} />刷新</button></header>
    {error ? <div className="studio-alert danger" role="alert">{error}</div> : null}
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">实验清单</span><h2>全部实验</h2></div><span className="studio-status-pill">共 {total} 项</span></div>
      <form className="history-filter-bar" onSubmit={(event) => { event.preventDefault(); void load(1); }}>
        <input aria-label="搜索实验" placeholder="搜索实验名称、数据集或 Run ID" value={query} onChange={(event) => setQuery(event.target.value)} />
        <select aria-label="控制方式筛选" value={controlMode} onChange={(event) => setControlMode(event.target.value)}><option value="">全部控制方式</option><option value="agent">自主优化实验</option><option value="hybrid">AI 辅助设计</option><option value="expert">专家设计</option></select>
        <select aria-label="排序" value={sort} onChange={(event) => setSort(event.target.value)}><option value="created_desc">时间从新到旧</option><option value="created_asc">时间从旧到新</option></select>
        <button className="primary-button" type="submit">查询</button>
      </form>
      {selected.length ? <div className="comparison-toolbar"><span>已选择 {selected.length}/2 个已完成实验</span><button className="secondary-button" disabled={selected.length !== 2} onClick={() => void compare()}><GitCompareArrows size={16} />比较</button></div> : null}
      {loading ? <HistorySkeleton /> : items.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>对比</th><th>实验</th><th>数据集</th><th>状态</th><th>最佳结果</th><th>控制方式</th><th>创建时间</th><th>操作</th></tr></thead><tbody>{items.map((item) => <tr key={item.run_id}>
        <td><input type="checkbox" aria-label={`选择 ${item.experiment_name}`} checked={selected.includes(item.run_id)} disabled={item.status.toLowerCase() !== "completed"} onChange={() => toggle(item.run_id)} /></td>
        <td><strong>{item.experiment_name}</strong><small className="table-subline">{item.run_id}</small></td><td>{item.dataset_name ?? item.dataset_id ?? "未记录"}</td><td><Status value={item.status} /></td>
        <td>{item.best_model_display_name ?? item.best_model ?? "尚未产生"}<small className="table-subline">{item.metric ?? "指标未记录"}: {typeof item.best_score === "number" ? item.best_score.toFixed(4) : "-"}</small></td>
        <td>{controlLabel(item.control_mode)}</td><td>{new Date(item.created_time).toLocaleString()}</td><td><div className="history-row-actions"><button onClick={() => openExperiment(item.run_id, item.status.toLowerCase() === "failed" ? "audit" : "results")}>{historyActionLabel(item.status)} <ArrowRight size={14} /></button></div></td>
      </tr>)}</tbody></table></div> : <section className="history-empty"><h3>没有符合条件的实验</h3><p>调整筛选条件，或从左侧“新建结构化表格实验”开始。</p></section>}
      <div className="pagination"><button className="secondary-button" disabled={page <= 1} onClick={() => void load(page - 1)}>上一页</button><span>{page} / {pageCount}</span><button className="secondary-button" disabled={page >= pageCount} onClick={() => void load(page + 1)}>下一页</button></div>
    </section>
    {comparison ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">可比性优先</span><h2>实验对比</h2></div><span className="studio-status-pill">{comparison.comparability?.status ?? (comparison.result_comparison.directly_comparable ? "comparable" : "not comparable")}</span></div>{comparison.comparability?.reasons.map((reason) => <p className="studio-note" key={reason}>{reason}</p>)}<div className="detail-fact-grid"><Fact label={comparison.experiment_a.experiment_name} value={comparison.result_comparison.best_score_a ?? "-"} /><Fact label={comparison.experiment_b.experiment_name} value={comparison.result_comparison.best_score_b ?? "-"} /><Fact label="差值" value={comparison.result_comparison.directly_comparable ? comparison.result_comparison.score_delta ?? "-" : "不可直接比较"} /></div></section> : null}
  </div>;
}

function Status({ value }: { value: string }) { const key = value.toLowerCase(); return <span className={`experiment-status ${key}`}>{({ completed: "已完成", running: "进行中", queued: "等待中", failed: "失败" } as Record<string, string>)[key] ?? value}</span>; }
function Fact({ label, value }: { label: string; value: string | number }) { return <div className="detail-fact"><span>{label}</span><strong>{value}</strong></div>; }
function HistorySkeleton() { return <div className="history-skeleton" aria-label="正在加载实验列表">{[1, 2, 3, 4].map((item) => <span key={item} />)}</div>; }
function controlLabel(value: string | null) { return ({ ai_auto: "自主优化", hybrid: "AI 辅助设计", expert: "专家设计" } as Record<string, string>)[value ?? ""] ?? "未记录"; }
function historyActionLabel(value: string) {
  const status = value.toLowerCase();
  if (status === "completed") return "查看结果";
  if (status === "failed") return "查看失败详情";
  if (status === "running" || status === "queued") return "查看运行";
  return "打开实验";
}
