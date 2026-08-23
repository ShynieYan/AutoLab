import { useEffect, useMemo, useState } from "react";

import { getRunStatus, getRunSummary } from "../api/client";
import { AppShell } from "../components/AppShell";
import {
  parseResultHash,
  resultUrl,
  type ResultLocation,
  type ResultTab
} from "../components/results/resultNavigation";
import { AgentPlanPage } from "../pages/AgentPlanPage";
import { DatasetLibraryPlaceholderPage } from "../pages/DatasetLibraryPlaceholderPage";
import { ExperimentDetailPage, type ExperimentDetailTab } from "../pages/ExperimentDetailPage";
import { ExperimentHistoryPage } from "../pages/ExperimentHistoryPage";
import { ExperimentResultPage } from "../pages/ExperimentResultPage";
import { ExperimentRunPage } from "../pages/ExperimentRunPage";
import { FeatureExperimentPage } from "../pages/FeatureExperimentPage";
import { HomePage } from "../pages/HomePage";
import { SettingsPage } from "../pages/SettingsPage";
import { TimeSeriesPlaceholderPage } from "../pages/TimeSeriesPlaceholderPage";
import { workflowStore } from "../stores/workflowStore";

export type PageKey = "home" | "feature" | "timeseries" | "dataset-library" | "plan" | "run" | "results" | "history" | "experiment-detail" | "settings";

function readDetailLocation(): { runId: string; tab: ExperimentDetailTab } | null {
  const match = globalThis.location?.hash.match(/^#\/experiments\/([^/]+)\/([^/]+)$/);
  if (!match) return null;
  return { runId: decodeURIComponent(match[1]), tab: match[2] as ExperimentDetailTab };
}

function currentRoute() {
  if (globalThis.location?.hash === "#/experiments") return { page: "history" as const, result: null, detail: null, run: null };
  const result = parseResultHash(globalThis.location?.hash ?? "");
  if (result) return { page: "results" as const, result, detail: null, run: null };
  const detail = readDetailLocation();
  if (detail?.tab === "audit") return { page: "run" as const, result: null, detail: null, run: { runId: detail.runId } };
  if (detail) return { page: "experiment-detail" as const, result: null, detail, run: null };
  return null;
}

export function App() {
  const restored = currentRoute();
  const [page, setPage] = useState<PageKey>(() => restored?.page ?? (workflowStore.getSnapshot().setupSession?.runId ? "run" : "home"));
  const [detailLocation, setDetailLocation] = useState(restored?.detail ?? null);
  const [resultLocation, setResultLocation] = useState<ResultLocation | null>(restored?.result ?? null);
  const [runLocation, setRunLocation] = useState(restored?.run ?? null);
  const [resultRestoring, setResultRestoring] = useState(Boolean(restored?.result));
  const [resultRestoreError, setResultRestoreError] = useState<string | null>(null);

  useEffect(() => {
    const restoreLocation = () => {
      const route = currentRoute();
      if (route?.page === "results") {
        setResultLocation(route.result);
        setDetailLocation(null);
        setRunLocation(null);
        setPage("results");
      } else if (route?.page === "run") {
        setRunLocation(route.run);
        setResultLocation(null);
        setDetailLocation(null);
        setPage("run");
      } else if (route?.page === "experiment-detail") {
        setDetailLocation(route.detail);
        setResultLocation(null);
        setRunLocation(null);
        setPage("experiment-detail");
      } else if (route?.page === "history") {
        setDetailLocation(null);
        setResultLocation(null);
        setRunLocation(null);
        setPage("history");
      } else if (page === "experiment-detail" || page === "results" || (page === "run" && runLocation)) {
        setRunLocation(null);
        setPage("history");
      }
    };
    globalThis.addEventListener("hashchange", restoreLocation);
    globalThis.addEventListener("popstate", restoreLocation);
    return () => {
      globalThis.removeEventListener("hashchange", restoreLocation);
      globalThis.removeEventListener("popstate", restoreLocation);
    };
  }, [page, runLocation]);

  useEffect(() => {
    if (page !== "results" || !resultLocation?.runId) return;
    const runId = resultLocation.runId;
    const currentRunId = workflowStore.getSnapshot().runStatus?.run_id;
    if (currentRunId === runId) {
      setResultRestoring(false);
      setResultRestoreError(null);
      return;
    }
    let active = true;
    setResultRestoring(true);
    setResultRestoreError(null);
    workflowStore.setResult(null);
    workflowStore.setSummary(null);
    workflowStore.setRunStatus(null);
    void getRunStatus(runId)
      .then(async (status) => {
        if (!active) return;
        workflowStore.setRunStatus(status);
        if (status.status === "completed") {
          try {
            workflowStore.setSummary(await getRunSummary(runId));
          } catch {
            // The Results page retries summary and falls back to the base result API.
          }
        }
      })
      .catch(() => {
        if (active) setResultRestoreError("未找到该实验结果，请返回实验中心。");
      })
      .finally(() => {
        if (active) setResultRestoring(false);
      });
    return () => { active = false; };
  }, [page, resultLocation?.runId]);

  function openResultLocation(runId: string, tab: ResultTab, mode: "push" | "replace" = "push") {
    const next = { runId, tab };
    setResultLocation(next);
    setDetailLocation(null);
    setRunLocation(null);
    setResultRestoreError(null);
    setPage("results");
    history[mode === "push" ? "pushState" : "replaceState"](next, "", resultUrl(runId, tab));
  }

  function openRunLocation(runId: string, mode: "push" | "replace" = "push") {
    const next = { runId };
    setRunLocation(next);
    setResultLocation(null);
    setDetailLocation(null);
    setPage("run");
    history[mode === "push" ? "pushState" : "replaceState"](next, "", `#/experiments/${encodeURIComponent(runId)}/audit`);
  }

  function navigate(next: PageKey) {
    if (next === "results") {
      const status = workflowStore.getSnapshot().runStatus;
      const runId = status?.run_id ?? resultLocation?.runId;
      if (runId) openResultLocation(runId, status?.status === "failed" ? "运行记录与审计" : "实验结论");
      else setPage("results");
      return;
    }
    if (next === "history") {
      setResultLocation(null);
      setDetailLocation(null);
      setRunLocation(null);
      setPage("history");
      history.replaceState(null, "", `${location.pathname}${location.search}#/experiments`);
      return;
    }
    if (next !== "experiment-detail" && (globalThis.location?.hash.startsWith("#/experiments/") || globalThis.location?.hash.startsWith("#/results/"))) {
      history.replaceState(null, "", `${location.pathname}${location.search}`);
    }
    setPage(next);
  }

  async function openExperiment(runId: string, tab: ExperimentDetailTab = "overview") {
    try {
      const runStatus = await getRunStatus(runId);
      workflowStore.setResult(null);
      workflowStore.setSummary(null);
      workflowStore.setRunStatus(runStatus);
      if (runStatus.status === "running" || runStatus.status === "queued") {
        openRunLocation(runId);
        return;
      }
      if (tab === "audit" || runStatus.status === "failed") {
        openRunLocation(runId);
        return;
      }
      if (runStatus.status === "completed") {
        try {
          workflowStore.setSummary(await getRunSummary(runId));
        } catch {
          // ExperimentResultPage will retry and safely fall back to the base result endpoint.
        }
      }
      openResultLocation(runId, "实验结论");
    } catch {
      const next = { runId, tab };
      setDetailLocation(next);
      setResultLocation(null);
      setPage("experiment-detail");
      history.pushState(next, "", `#/experiments/${encodeURIComponent(runId)}/${tab}`);
    }
  }

  function changeResultTab(tab: ResultTab) {
    if (!resultLocation) return;
    openResultLocation(resultLocation.runId, tab);
  }

  function changeDetailTab(tab: ExperimentDetailTab) {
    if (!detailLocation) return;
    setDetailLocation({ ...detailLocation, tab });
    history.replaceState(null, "", `#/experiments/${encodeURIComponent(detailLocation.runId)}/${tab}`);
  }

  const currentPage = useMemo(() => {
    switch (page) {
      case "feature":
        return <FeatureExperimentPage navigate={navigate} />;
      case "timeseries":
        return <TimeSeriesPlaceholderPage navigate={navigate} />;
      case "dataset-library":
        return <DatasetLibraryPlaceholderPage navigate={navigate} />;
      case "plan":
        return <AgentPlanPage navigate={navigate} />;
      case "run":
        return <ExperimentRunPage navigate={navigate} historicalRunId={runLocation?.runId ?? null} />;
      case "results":
        return <ExperimentResultPage navigate={navigate} initialTab={resultLocation?.tab} restoring={resultRestoring} restoreError={resultRestoreError} onTabChange={changeResultTab} />;
      case "history":
        return <ExperimentHistoryPage navigate={navigate} openExperiment={openExperiment} />;
      case "experiment-detail":
        return detailLocation ? <ExperimentDetailPage runId={detailLocation.runId} initialTab={detailLocation.tab} navigate={navigate} changeTab={changeDetailTab} /> : <ExperimentHistoryPage navigate={navigate} openExperiment={openExperiment} />;
      case "settings":
        return <SettingsPage />;
      case "home":
      default:
        return <HomePage navigate={navigate} />;
    }
  }, [page, detailLocation, resultLocation, runLocation, resultRestoring, resultRestoreError]);

  return (
    <AppShell currentPage={page} navigate={navigate} openExperiment={openExperiment}>
      {currentPage}
    </AppShell>
  );
}
