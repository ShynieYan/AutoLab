import { useEffect, useMemo, useState } from "react";

import { AppShell } from "../components/AppShell";
import { AgentPlanPage } from "../pages/AgentPlanPage";
import { DatasetLibraryPlaceholderPage } from "../pages/DatasetLibraryPlaceholderPage";
import { ExperimentResultPage } from "../pages/ExperimentResultPage";
import { ExperimentRunPage } from "../pages/ExperimentRunPage";
import { FeatureExperimentPage } from "../pages/FeatureExperimentPage";
import { HomePage } from "../pages/HomePage";
import { ExperimentHistoryPage } from "../pages/ExperimentHistoryPage";
import { ExperimentDetailPage, type ExperimentDetailTab } from "../pages/ExperimentDetailPage";
import { SettingsPage } from "../pages/SettingsPage";
import { TimeSeriesPlaceholderPage } from "../pages/TimeSeriesPlaceholderPage";
import { getRunStatus, getRunSummary } from "../api/client";
import type { ResultTab } from "../components/results/resultNavigation";
import { workflowStore } from "../stores/workflowStore";

export type PageKey = "home" | "feature" | "timeseries" | "dataset-library" | "plan" | "run" | "results" | "history" | "experiment-detail" | "settings";

function readDetailLocation(): { runId: string; tab: ExperimentDetailTab } | null {
  const match = globalThis.location?.hash.match(/^#\/experiments\/([^/]+)\/([^/]+)$/);
  if (!match) return null;
  return { runId: decodeURIComponent(match[1]), tab: match[2] as ExperimentDetailTab };
}

export function App() {
  const restoredDetail = readDetailLocation();
  const [page, setPage] = useState<PageKey>(() => restoredDetail ? "experiment-detail" : workflowStore.getSnapshot().setupSession?.runId ? "run" : "home");
  const [detailLocation, setDetailLocation] = useState(restoredDetail);
  const [resultInitialTab, setResultInitialTab] = useState<ResultTab>("实验结论");

  useEffect(() => {
    const restoreLocation = () => {
      const value = readDetailLocation();
      if (value) { setDetailLocation(value); setPage("experiment-detail"); }
      else if (page === "experiment-detail") setPage("history");
    };
    globalThis.addEventListener("hashchange", restoreLocation);
    globalThis.addEventListener("popstate", restoreLocation);
    return () => { globalThis.removeEventListener("hashchange", restoreLocation); globalThis.removeEventListener("popstate", restoreLocation); };
  }, [page]);

  function navigate(next: PageKey) {
    if (next !== "experiment-detail" && globalThis.location?.hash.startsWith("#/experiments/")) history.replaceState(null, "", `${location.pathname}${location.search}`);
    setPage(next);
  }
  async function openExperiment(runId: string, tab: ExperimentDetailTab = "overview") {
    try {
      const runStatus = await getRunStatus(runId);
      workflowStore.setResult(null);
      workflowStore.setRunStatus(runStatus);
      if (runStatus.status === "running" || runStatus.status === "queued") {
        navigate("run");
        return;
      }
      if (runStatus.status === "completed") {
        try {
          workflowStore.setSummary(await getRunSummary(runId));
        } catch {
          // ExperimentResultPage will retry and safely fall back to the base result endpoint.
        }
      }
      setResultInitialTab(tab === "audit" ? "复现与审计" : "实验结论");
      navigate("results");
    } catch {
      const next = { runId, tab };
      setDetailLocation(next);
      setPage("experiment-detail");
      history.pushState(next, "", `#/experiments/${encodeURIComponent(runId)}/${tab}`);
    }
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
        return <ExperimentRunPage navigate={navigate} />;
      case "results":
        return <ExperimentResultPage navigate={navigate} initialTab={resultInitialTab} />;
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
  }, [page, detailLocation, resultInitialTab]);

  return (
    <AppShell currentPage={page} navigate={navigate} openExperiment={openExperiment}>
      {currentPage}
    </AppShell>
  );
}
