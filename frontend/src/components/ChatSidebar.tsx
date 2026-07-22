import { Archive, Boxes, CheckCircle2, ChevronDown, CircleX, FlaskConical, Gauge, History, PackageCheck, PlayCircle, Plus, RefreshCw, Settings } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import type { PageKey } from "../app/App";
import { getExperimentHistory, getExperimentNavigationSummary } from "../api/client";
import type { ExperimentDetailTab } from "../pages/ExperimentDetailPage";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentHistoryItem, ExperimentNavigationSummary } from "../types/p0";

type Props = { currentPage: PageKey; navigate: (page: PageKey) => void; openExperiment: (runId: string, tab?: ExperimentDetailTab) => void };

export function ChatSidebar({ currentPage, navigate, openExperiment }: Props) {
  const [items, setItems] = useState<ExperimentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<ExperimentNavigationSummary | null>(null);
  const [error, setError] = useState(false);
  const [recentOpen, setRecentOpen] = useState(true);

  async function refresh() {
    try { const [value, navigation] = await Promise.all([getExperimentHistory({ page: 1, page_size: 5, sort: "created_desc" }), getExperimentNavigationSummary()]); setItems(value.items); setTotal(navigation.total); setSummary(navigation); setError(false); }
    catch { setError(true); }
  }
  useEffect(() => { void refresh(); const timer = globalThis.setInterval(() => void refresh(), 30_000); return () => globalThis.clearInterval(timer); }, []);
  const counts = useMemo(() => ({ running: summary?.running ?? 0, completed: summary?.completed ?? 0, failed: summary?.failed ?? 0, agent: summary?.agent ?? 0, packages: summary?.model_packages ?? 0, reproducible: summary?.reproductions ?? 0, deployment: summary?.deployment_validations ?? 0 }), [summary]);
  function startNew() { workflowStore.reset(); navigate("home"); }
  function openCenter(params = "") { history.replaceState(null, "", `${location.pathname}${params}`); navigate("history"); }

  return <aside className="chat-sidebar">
    <div className="sidebar-fixed-top"><button className="sidebar-brand brand-button" onClick={startNew}><span className="sidebar-logo-mark">A</span><strong>AutoML Lab</strong></button><button className="new-experiment-button" onClick={startNew}><Plus size={17} />新建自动优化任务</button></div>
    <div className="sidebar-scroll">
      <SidebarSection title="实验中心" icon={<FlaskConical size={15} />}>
        <NavItem label="进行中" count={counts.running} icon={<PlayCircle size={15} />} onClick={() => openCenter("?status=running")} />
        <NavItem label="已完成" count={counts.completed} icon={<CheckCircle2 size={15} />} onClick={() => openCenter("?status=completed")} />
        <NavItem label="失败" count={counts.failed} icon={<CircleX size={15} />} onClick={() => openCenter("?status=failed")} />
        <NavItem label="自主优化" count={counts.agent} icon={<RefreshCw size={15} />} onClick={() => openCenter("?control_mode=agent")} />
      </SidebarSection>
      <SidebarSection title="实验资产" icon={<Boxes size={15} />}>
        <NavItem label="模型交付包" count={counts.packages} icon={<PackageCheck size={15} />} onClick={() => openCenter("?asset=model-package")} />
        <NavItem label="复现记录" count={counts.reproducible} icon={<Archive size={15} />} onClick={() => openCenter("?asset=reproducibility")} />
        <NavItem label="部署验证" count={counts.deployment} icon={<Gauge size={15} />} onClick={() => openCenter("?asset=deployment")} />
      </SidebarSection>
      <SidebarSection title="智能能力" icon={<Settings size={15} />}>
        <NavItem label="LLM 设置 · Alpha" icon={<Settings size={15} />} onClick={() => navigate("settings")} />
      </SidebarSection>
      <SidebarSection title="预览能力" icon={<PackageCheck size={15} />}>
        <NavItem label="部署代码生成 Preview" icon={<PackageCheck size={15} />} onClick={() => openCenter("?asset=model-package")} />
      </SidebarSection>
      <section className="sidebar-section"><button className="sidebar-section-toggle" onClick={() => setRecentOpen((value) => !value)}><span>最近实验</span><ChevronDown className={recentOpen ? "rotated" : ""} size={14} /></button>{recentOpen ? <div className="recent-list">{items.slice(0, 5).map((item) => { const status = safeStatus(item.status); return <button className="recent-item compact" key={item.run_id} onClick={() => openExperiment(item.run_id, item.artifact_available ? "results" : "overview")}><span className="recent-icon table"><FlaskConical size={14} /></span><span className="experiment-name">{item.experiment_name || "未命名实验"}</span><span className={`sidebar-status-pill ${status}`}>{shortStatus(status)}</span></button>; })}{!items.length ? <div className="sidebar-empty">{error ? "实验索引暂不可用" : "暂无实验"}</div> : null}</div> : null}</section>
    </div>
    <div className="sidebar-footer"><button className={`sidebar-nav-item ${currentPage === "history" ? "active" : ""}`} onClick={() => openCenter()}><History size={17} />实验中心 <span className="sidebar-count">{total}</span></button><button className={`sidebar-nav-item ${currentPage === "settings" ? "active" : ""}`} onClick={() => navigate("settings")}><Settings size={17} />工作区管理</button><div className="mock-mode-pill">P2 Alpha-1 · Preview 需人工确认</div></div>
  </aside>;
}

function SidebarSection({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) { return <section className="sidebar-section sidebar-nav-group"><div className="sidebar-group-label">{icon}<span>{title}</span></div><div className="sidebar-group-items">{children}</div></section>; }
function NavItem({ label, count, icon, onClick }: { label: string; count?: number; icon: ReactNode; onClick: () => void }) { return <button className="sidebar-nav-item compact" onClick={onClick}>{icon}<span>{label}</span>{typeof count === "number" ? <span className="sidebar-count">{count}</span> : null}</button>; }
function safeStatus(value: unknown) { return typeof value === "string" && value.trim() ? value.toLowerCase() : "unknown"; }
function shortStatus(value: unknown) { const status = safeStatus(value); return ({ completed: "完成", running: "运行中", queued: "等待", failed: "失败", unknown: "未知" } as Record<string, string>)[status] ?? status; }
