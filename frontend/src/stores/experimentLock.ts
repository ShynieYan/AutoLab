import type { ExperimentRunStatus } from "../types/p0";
import type { SetupSession } from "../types/setupV2";

const lockedPlanStatuses = new Set(["running", "completed", "failed"]);

export function isExperimentLocked(
  session: SetupSession | null,
  runStatus?: ExperimentRunStatus | null,
  hasResult = false,
): boolean {
  if (!session) return Boolean(runStatus?.run_id || hasResult);
  return Boolean(
    session.runId
    || runStatus?.run_id
    || hasResult
    || session.executionStatus !== "idle"
    || (session.planStatus && lockedPlanStatuses.has(session.planStatus)),
  );
}

export const experimentLockedMessage =
  "当前实验已进入运行阶段，设置和方案已锁定。若需要调整，请基于本次实验创建新的实验草案。";
