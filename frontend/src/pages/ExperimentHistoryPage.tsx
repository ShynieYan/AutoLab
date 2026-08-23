import { ArrowRight, GitCompareArrows, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import { compareExperiments, getExperimentHistory } from "../api/client";
import type { ExperimentDetailTab } from "./ExperimentDetailPage";
import type { ExperimentComparisonResponse, ExperimentHistoryItem } from "../types/p0";
import { FeedbackState } from "../components/feedback/FeedbackState";

type Props = { navigate: (page: PageKey) => void; openExperiment: (runId: string, tab?: ExperimentDetailTab) => void };

export function ExperimentHistoryPage({ openExperiment }: Props) {
  const search = new URLSearchParams(globalThis.location?.search ?? "");
  const [items, setItems] = useState<ExperimentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState(search.get("status") ?? "");
  const [sort, setSort] = useState("created_desc");
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ExperimentComparisonResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(nextPage = page) {
    setLoading(true); setError(null);
    try {
      const response = await getExperimentHistory({ query, status, sort, page: nextPage, page_size: 20 });
      setItems(response.items);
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
    globalThis.addEventListener("popstate", syncStatusFromLocation);
    return () => {
      globalThis.removeEventListener("autolab:history-filter", syncStatusFromLocation);
      globalThis.removeEventListener("popstate", syncStatusFromLocation);
    };
  }, []);

  function selectStatus(nextStatus: string) {
    const params = new URLSearchParams(globalThis.location.search);
    if (nextStatus) params.set("status", nextStatus); else params.delete("status");
    const queryString = params.toString();
    history.pushState(null, "", `${location.pathname}${queryString ? `?${queryString}` : ""}#/experiments`);
    setStatus(nextStatus);
    setPage(1);
  }

  function toggle(runId: string) { setSelected((current) => current.includes(runId) ? current.filter((item) => item !== runId) : current.length < 2 ? [...current, runId] : [current[1], runId]); }
  async function compare() {
    if (selected.length !== 2) return;
    setError(null);
    try { setComparison(await compareExperiments(selected[0], selected[1])); } catch (reason) { setError(reason instanceof Error ? reason.message : "实验对比失败"); }
  }
  const pageCount = Math.max(1, Math.ceil(total / 20));
  const view = getHistoryView(status);

  return <div className={`studio-page history-page core-console-page history-view-${view.key}`}>
    <header className="studio-page-header history-page-header"><div><span className="studio-kicker">{view.kicker}</span><h1>{view.title}</h1><p>{view.description}</p></div><div className="history-header-actions"><span className={`history-view-badge ${view.key}`}>{view.badge}</span><button className="secondary-button" onClick={() => void load()}><RefreshCw size={16} />刷新</button></div></header>
    {error ? <div className="studio-alert danger" role="alert">{error}</div> : null}
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">实验清单</span><h2>{view.listTitle}</h2></div><span className="studio-status-pill">共 {total} 项</span></div>
      <div className="history-status-filter" role="group" aria-label="状态筛选">
        {[{ value: "", label: "全部" }, { value: "running", label: "运行中" }, { value: "completed", label: "已完成" }, { value: "failed", label: "失败" }].map((option) => <button type="button" className={status === option.value ? "active" : ""} aria-pressed={status === option.value} key={option.value || "all"} onClick={() => selectStatus(option.value)}>{option.label}</button>)}
      </div>
      <form className="history-filter-bar" onSubmit={(event) => { event.preventDefault(); void load(1); }}>
        <input aria-label="搜索实验" placeholder="搜索实验名称、数据集或 Run ID" value={query} onChange={(event) => setQuery(event.target.value)} />
        <select aria-label="排序" value={sort} onChange={(event) => setSort(event.target.value)}><option value="created_desc">时间从新到旧</option><option value="created_asc">时间从旧到新</option></select>
        <button className="primary-button" type="submit">查询</button>
      </form>
      {selected.length ? <div className="comparison-toolbar"><span>已选择 {selected.length}/2 个已完成实验</span><button className="secondary-button" disabled={selected.length !== 2} onClick={() => void compare()}><GitCompareArrows size={16} />比较</button></div> : null}
      {loading ? <HistorySkeleton /> : items.length ? <div className="table-wrap studio-table-card history-experiment-table"><table><colgroup><col className="history-col-compare"/><col className="history-col-experiment"/><col className="history-col-dataset"/><col className="history-col-status"/><col className="history-col-result"/><col className="history-col-time"/><col className="history-col-action"/></colgroup><thead><tr><th>对比</th><th>实验</th><th>数据集</th><th>状态</th><th>最佳结果</th><th>创建时间</th><th>操作</th></tr></thead><tbody>{items.map((item) => <tr key={item.run_id} className={`history-row ${item.status.toLowerCase()}`}>
        <td data-label="对比"><input type="checkbox" aria-label={`选择 ${item.experiment_name}`} checked={selected.includes(item.run_id)} disabled={item.status.toLowerCase() !== "completed"} onChange={() => toggle(item.run_id)} /></td>
        <td data-label="实验" className="history-experiment-cell" title={item.experiment_name}><strong>{item.experiment_name}</strong><small className="table-subline" title={item.run_id}>Run {shortRunId(item.run_id)}</small></td><td data-label="数据集" className="history-dataset-cell" title={item.dataset_name ?? item.dataset_id ?? "未记录"}><span>{item.dataset_name ?? item.dataset_id ?? "未记录"}</span></td><td data-label="状态"><Status value={item.status} /></td>
        <td data-label="最佳结果" className="history-result-cell" title={item.best_model_display_name ?? item.best_model ?? "尚未产生"}><span>{item.best_model_display_name ?? item.best_model ?? "尚未产生"}</span><small className="table-subline numeric-cell">{item.metric ?? "指标未记录"}: {typeof item.best_score === "number" ? item.best_score.toFixed(4) : "-"}</small></td>
        <td data-label="创建时间" className="history-time-cell"><time dateTime={item.created_time}>{formatCreatedTime(item.created_time)}</time><small className="table-subline">{formatCreatedDate(item.created_time)}</small></td><td data-label="操作" className="history-action-cell"><div className="history-row-actions"><button onClick={() => openExperiment(item.run_id, item.status.toLowerCase() === "failed" ? "audit" : "results")}>{historyActionLabel(item.status)} <ArrowRight size={14} /></button></div></td>
      </tr>)}</tbody></table></div> : <FeedbackState className="history-empty" title={view.emptyTitle} description={view.emptyDescription} />}
      <div className="pagination"><button className="secondary-button" disabled={page <= 1} onClick={() => void load(page - 1)}>上一页</button><span>{page} / {pageCount}</span><button className="secondary-button" disabled={page >= pageCount} onClick={() => void load(page + 1)}>下一页</button></div>
    </section>
    {comparison ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">可比性优先</span><h2>实验对比</h2></div><span className="studio-status-pill">{comparison.comparability?.status ?? (comparison.result_comparison.directly_comparable ? "comparable" : "not comparable")}</span></div>{comparison.comparability?.reasons.map((reason) => <p className="studio-note" key={reason}>{reason}</p>)}<div className="detail-fact-grid"><Fact label={comparison.experiment_a.experiment_name} value={comparison.result_comparison.best_score_a ?? "-"} /><Fact label={comparison.experiment_b.experiment_name} value={comparison.result_comparison.best_score_b ?? "-"} /><Fact label="差值" value={comparison.result_comparison.directly_comparable ? comparison.result_comparison.score_delta ?? "-" : "不可直接比较"} /></div></section> : null}
  </div>;
}

function getHistoryView(status: string) {
  const views = {
    running: {
      key: "running",
      kicker: "当前执行",
      title: "运行中的实验",
      description: "集中查看正在执行和等待执行的实验，并进入 Run 页面跟踪当前进度。",
      badge: "运行中",
      listTitle: "运行任务",
      emptyTitle: "暂无运行中的实验",
      emptyDescription: "当前没有正在执行的任务；新任务启动后会显示在这里。",
    },
    completed: {
      key: "completed",
      kicker: "结果归档",
      title: "已完成实验",
      description: "快速识别最佳模型与主指标，并进入 Results 查看评估、交付和审计记录。",
      badge: "已完成",
      listTitle: "已完成任务",
      emptyTitle: "暂无已完成实验",
      emptyDescription: "实验完成后会归档在这里，并保留结果与交付入口。",
    },
    failed: {
      key: "failed",
      kicker: "异常排查",
      title: "失败实验",
      description: "查看未完成实验的失败状态，并进入运行记录与审计定位原因。",
      badge: "失败",
      listTitle: "失败任务",
      emptyTitle: "暂无失败实验",
      emptyDescription: "当前没有失败任务。",
    },
  } as const;
  return views[status as keyof typeof views] ?? {
    key: "all",
    kicker: "统一实验入口",
    title: "实验中心",
    description: "按状态查询、比较并进入统一实验详情；历史实验不会从这里直接重新运行。",
    badge: "全部状态",
    listTitle: "全部实验",
    emptyTitle: "没有符合条件的实验",
    emptyDescription: "调整筛选条件，或从左侧“新建自动优化任务”开始。",
  };
}

function Status({ value }: { value: string }) { const key = value.toLowerCase(); return <span className={`experiment-status ${key}`}>{({ completed: "已完成", running: "进行中", queued: "等待中", failed: "失败" } as Record<string, string>)[key] ?? value}</span>; }
function Fact({ label, value }: { label: string; value: string | number }) { return <div className="detail-fact"><span>{label}</span><strong>{value}</strong></div>; }
function HistorySkeleton() { return <div className="history-skeleton" aria-label="正在加载实验列表">{[1, 2, 3, 4].map((item) => <span key={item} />)}</div>; }
function historyActionLabel(value: string) {
  const status = value.toLowerCase();
  if (status === "completed") return "查看结果";
  if (status === "failed") return "查看失败详情";
  if (status === "running" || status === "queued") return "查看运行";
  return "打开实验";
}
function shortRunId(value: string) { return value.length > 10 ? `${value.slice(0, 8)}…` : value; }
function formatCreatedTime(value: string) { return new Date(value).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); }
function formatCreatedDate(value: string) { return new Date(value).toLocaleDateString(); }
