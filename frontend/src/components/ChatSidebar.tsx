import { Activity, CheckCircle2, ChevronDown, Database, FolderOpen, History, Plus, Search, Settings, Table2 } from "lucide-react";
import { useMemo, useState } from "react";

import type { PageKey } from "../app/App";
import { useWorkflow } from "../stores/useWorkflow";
import { workflowStore } from "../stores/workflowStore";

type ChatSidebarProps = {
  currentPage: PageKey;
  navigate: (page: PageKey) => void;
};

type ExperimentItem = {
  name: string;
  kind: "table" | "series";
  page: PageKey;
  status: "Draft" | "Running" | "Finished";
};

const statusLabel: Record<ExperimentItem["status"], string> = {
  Draft: "草稿",
  Running: "运行中",
  Finished: "已完成"
};

export function ChatSidebar({ currentPage, navigate }: ChatSidebarProps) {
  const { confirmedPlan, dataset, draft, lifecycle, result, runStatus } = useWorkflow();
  const [query, setQuery] = useState("");
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    running: false,
    completed: false,
    recent: true
  });

  function startNewExperiment() {
    workflowStore.reset();
    navigate("home");
  }

  const currentExperiment = useMemo<ExperimentItem | null>(() => {
    const name = confirmedPlan?.experiment_name || draft?.experiment_name || dataset?.filename;
    if (!name) return null;
    return {
      name,
      kind: "table",
      page: lifecycle === "Finished" ? "results" : lifecycle === "Running" ? "run" : "feature",
      status: lifecycle
    };
  }, [confirmedPlan?.experiment_name, dataset?.filename, draft?.experiment_name, lifecycle]);

  const runningExperiments = currentExperiment && runStatus && runStatus.status !== "completed" && runStatus.status !== "failed" ? [currentExperiment] : [];
  const completedExperiments = currentExperiment && (result || runStatus?.status === "completed" || runStatus?.status === "failed") ? [currentExperiment] : [];
  const recentExperiments = currentExperiment ? [currentExperiment] : [];

  function filterItems(items: ExperimentItem[]) {
    const normalizedQuery = query.trim().toLowerCase();
    if (!normalizedQuery) return items;
    return items.filter((item) => item.name.toLowerCase().includes(normalizedQuery) || statusLabel[item.status].includes(query.trim()));
  }

  function toggleGroup(group: string) {
    setOpenGroups((current) => ({ ...current, [group]: !current[group] }));
  }

  return (
    <aside className="chat-sidebar">
      <div className="sidebar-fixed-top">
        <button className="sidebar-brand brand-button" type="button" onClick={startNewExperiment}>
          <span className="sidebar-logo-mark">A</span>
          <strong>AutoML Lab</strong>
        </button>

        <button className="new-experiment-button" type="button" onClick={startNewExperiment}>
          <Plus size={17} />
          开启新实验
        </button>

        <label className="sidebar-search" aria-label="搜索实验">
          <Search size={16} />
          <input value={query} placeholder="搜索当前实验" onChange={(event) => setQuery(event.target.value)} />
        </label>

      </div>

      <div className="sidebar-scroll">
        <SidebarGroup title="运行中实验" groupKey="running" isOpen={openGroups.running} items={filterItems(runningExperiments)} currentPage={currentPage} navigate={navigate} onToggle={toggleGroup} />
        <SidebarGroup title="已完成实验" groupKey="completed" isOpen={openGroups.completed} items={filterItems(completedExperiments)} currentPage={currentPage} navigate={navigate} onToggle={toggleGroup} />
        <SidebarGroup title="最近实验" groupKey="recent" isOpen={openGroups.recent} items={filterItems(recentExperiments)} currentPage={currentPage} navigate={navigate} onToggle={toggleGroup} />
      </div>

      <div className="sidebar-footer">
        <button className={`sidebar-nav-item ${currentPage === "history" ? "active" : ""}`} type="button" onClick={() => navigate("history")}>
          <History size={17} />
          实验历史
        </button>
        <button className={`sidebar-nav-item ${currentPage === "settings" ? "active" : ""}`} type="button" onClick={() => navigate("settings")}>
          <Settings size={17} />
          设置
        </button>
        <div className="mock-mode-pill">结构化表格 AutoML</div>
      </div>
    </aside>
  );
}

function SidebarGroup({
  title,
  groupKey,
  isOpen,
  items,
  currentPage,
  navigate,
  onToggle
}: {
  title: string;
  groupKey: string;
  isOpen: boolean;
  items: ExperimentItem[];
  currentPage: PageKey;
  navigate: (page: PageKey) => void;
  onToggle: (group: string) => void;
}) {
  return (
    <section className="sidebar-section">
      <button className="sidebar-section-toggle" type="button" onClick={() => onToggle(groupKey)}>
        <span>{title}</span>
        <ChevronDown className={isOpen ? "rotated" : ""} size={14} />
      </button>
      {isOpen ? (
        <div className="recent-list">
          {items.length ? (
            items.map((item, index) => (
              <button
                key={`${title}-${item.name}-${index}`}
                className={`recent-item compact ${currentPage === item.page ? "active-soft" : ""}`}
                type="button"
                onClick={() => navigate(item.page)}
              >
                <span className={`recent-icon ${item.kind}`}>{item.kind === "table" ? <Table2 size={14} /> : <Activity size={14} />}</span>
                <span className="experiment-name">{item.name}</span>
                <span className={`sidebar-status-pill ${item.status.toLowerCase()}`}>
                  {item.status === "Running" ? <Database size={12} /> : null}
                  {item.status === "Finished" ? <CheckCircle2 size={12} /> : null}
                  {statusLabel[item.status]}
                </span>
              </button>
            ))
          ) : (
            <div className="sidebar-empty">暂无</div>
          )}
        </div>
      ) : null}
    </section>
  );
}
