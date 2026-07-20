import { useSyncExternalStore } from "react";

import { workflowStore } from "./workflowStore";

export function useWorkflow() {
  return useSyncExternalStore(workflowStore.subscribe, workflowStore.getSnapshot, workflowStore.getSnapshot);
}

