import { ChevronDown, FlaskConical, History, Plus, Settings } from "lucide-react";
import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import { getExperimentHistory } from "../api/client";
import type { ExperimentDetailTab } from "../pages/ExperimentDetailPage";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentHistoryItem } from "../types/p0";

type Props = {
  currentPage: PageKey;
  navigate: (page: PageKey) => void;
  openExperiment: (runId: string, tab?: ExperimentDetailTab) => void;
};

export function ChatSidebar({ currentPage, navigate, openExperiment }: Props) {
  const [items, setItems] = useState<ExperimentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState(false);
  const [recentOpen, setRecentOpen] = useState(true);

  async function refresh() {
    try {
      const value = await getExperimentHistory({ page: 1, page_size: 3, sort: "created_desc" });
      setItems(value.items);
      setTotal(value.total);
      setError(false);
    } catch {
      setError(true);
    }
  }

  useEffect(() => {
    void refresh();
    const timer = globalThis.setInterval(() => void refresh(), 30_000);
    return () => globalThis.clearInterval(timer);
  }, []);

  function startNew() {
    workflowStore.reset();
    navigate("feature");
  }

  function openCenter() {
    history.replaceState(null, "", `${location.pathname}#/experiments`);
    globalThis.dispatchEvent(new Event("autolab:history-filter"));
    navigate("history");
  }

  function openRecent(item: ExperimentHistoryItem) {
    const status = safeStatus(item.status);
    const currentRunId = workflowStore.getSnapshot().setupSession?.runId;
    if (["running", "queued"].includes(status) && currentRunId === item.run_id) {
      navigate("run");
      return;
    }
    if (status === "completed") openExperiment(item.run_id, "results");
    else if (status === "failed") openExperiment(item.run_id, "audit");
    else openExperiment(item.run_id, "overview");
  }

  return (
    <aside className="chat-sidebar">
      <div className="sidebar-fixed-top">
        <button className="sidebar-brand brand-button" onClick={() => navigate("home")} aria-label="返回 AutoLab 首页">
          <span className="sidebar-logo-mark">A</span>
          <strong>AutoML Lab</strong>
        </button>
        <button className="new-experiment-button" onClick={startNew}>
          <Plus size={17} />
          新建自动优化任务
        </button>
      </div>
      <div className="sidebar-scroll">
        <button
          className={`sidebar-nav-item ${currentPage === "history" || currentPage === "experiment-detail" ? "active" : ""}`}
          onClick={() => openCenter()}
        >
          <History size={17} />
          <span>实验中心</span>
          <span className="sidebar-count">{total}</span>
        </button>
        <section className="sidebar-section">
          <button
            className="sidebar-section-toggle"
            onClick={() => setRecentOpen((value) => !value)}
            aria-expanded={recentOpen}
          >
            <span>最近实验</span>
            <ChevronDown className={recentOpen ? "rotated" : ""} size={14} />
          </button>
          {recentOpen ? (
            <div className="recent-list">
              {items.slice(0, 3).map((item) => {
                const status = safeStatus(item.status);
                return (
                  <button className="recent-item compact" key={item.run_id} onClick={() => openRecent(item)}>
                    <span className="recent-icon table"><FlaskConical size={14} /></span>
                    <span className="experiment-name">{item.experiment_name || "未命名实验"}</span>
                    <span className={`sidebar-status-pill ${status}`}>{shortStatus(status)}</span>
                  </button>
                );
              })}
              {!items.length ? <div className="sidebar-empty">{error ? "实验索引暂不可用" : "暂无实验"}</div> : null}
            </div>
          ) : null}
        </section>
      </div>
      <div className="sidebar-footer">
        <button
          className={`sidebar-nav-item ${currentPage === "settings" ? "active" : ""}`}
          onClick={() => navigate("settings")}
        >
          <Settings size={17} />
          <span>设置</span>
        </button>
      </div>
    </aside>
  );
}

function safeStatus(value: unknown) {
  return typeof value === "string" && value.trim() ? value.toLowerCase() : "unknown";
}

function shortStatus(value: unknown) {
  const status = safeStatus(value);
  return ({ completed: "完成", running: "运行中", queued: "等待", failed: "失败", unknown: "未知" } as Record<string, string>)[status] ?? status;
}
