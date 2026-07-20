import { useMemo, useState } from "react";

import { AppShell } from "../components/AppShell";
import { AgentPlanPage } from "../pages/AgentPlanPage";
import { DatasetLibraryPlaceholderPage } from "../pages/DatasetLibraryPlaceholderPage";
import { ExperimentResultPage } from "../pages/ExperimentResultPage";
import { ExperimentRunPage } from "../pages/ExperimentRunPage";
import { FeatureExperimentPage } from "../pages/FeatureExperimentPage";
import { HomePage } from "../pages/HomePage";
import { ExperimentHistoryPage } from "../pages/ExperimentHistoryPage";
import { SettingsPage } from "../pages/SettingsPage";
import { TimeSeriesPlaceholderPage } from "../pages/TimeSeriesPlaceholderPage";
import { workflowStore } from "../stores/workflowStore";

export type PageKey = "home" | "feature" | "timeseries" | "dataset-library" | "plan" | "run" | "results" | "history" | "settings";

export function App() {
  const [page, setPage] = useState<PageKey>(() => workflowStore.getSnapshot().setupSession?.runId ? "run" : "home");

  const currentPage = useMemo(() => {
    switch (page) {
      case "feature":
        return <FeatureExperimentPage navigate={setPage} />;
      case "timeseries":
        return <TimeSeriesPlaceholderPage navigate={setPage} />;
      case "dataset-library":
        return <DatasetLibraryPlaceholderPage navigate={setPage} />;
      case "plan":
        return <AgentPlanPage navigate={setPage} />;
      case "run":
        return <ExperimentRunPage navigate={setPage} />;
      case "results":
        return <ExperimentResultPage navigate={setPage} />;
      case "history":
        return <ExperimentHistoryPage navigate={setPage} />;
      case "settings":
        return <SettingsPage />;
      case "home":
      default:
        return <HomePage navigate={setPage} />;
    }
  }, [page]);

  return (
    <AppShell currentPage={page} navigate={setPage}>
      {currentPage}
    </AppShell>
  );
}
