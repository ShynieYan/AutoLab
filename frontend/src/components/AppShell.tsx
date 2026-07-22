import type { ReactNode } from "react";

import type { PageKey } from "../app/App";
import { ChatSidebar } from "./ChatSidebar";
import type { ExperimentDetailTab } from "../pages/ExperimentDetailPage";

type AppShellProps = {
  currentPage: PageKey;
  navigate: (page: PageKey) => void;
  openExperiment: (runId: string, tab?: ExperimentDetailTab) => void;
  children: ReactNode;
};

export function AppShell({ currentPage, navigate, openExperiment, children }: AppShellProps) {
  return (
    <div className={`app-shell app-shell--${currentPage}`}>
      <ChatSidebar currentPage={currentPage} navigate={navigate} openExperiment={openExperiment} />
      <main className="app-main">
        <div className="content-wrap">{children}</div>
      </main>
    </div>
  );
}
