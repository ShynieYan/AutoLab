import type { ReactNode } from "react";

import type { PageKey } from "../app/App";
import { ChatSidebar } from "./ChatSidebar";

type AppShellProps = {
  currentPage: PageKey;
  navigate: (page: PageKey) => void;
  children: ReactNode;
};

export function AppShell({ currentPage, navigate, children }: AppShellProps) {
  return (
    <div className={`app-shell app-shell--${currentPage}`}>
      <ChatSidebar currentPage={currentPage} navigate={navigate} />
      <main className="app-main">
        <div className="content-wrap">{children}</div>
      </main>
    </div>
  );
}
