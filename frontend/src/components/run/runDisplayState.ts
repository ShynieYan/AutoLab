import type { ExperimentRunStatus } from "../../types/p0";

export function successfulModelCountLabel(
  run: Pick<ExperimentRunStatus, "completed_models"> | null | undefined,
  hasCandidate: boolean,
): string | number {
  if (!run) return "正在读取";
  if (run.completed_models.length) return run.completed_models.length;
  return hasCandidate ? "未结构化记录" : 0;
}

export function failedModelCountLabel(
  run: Pick<ExperimentRunStatus, "failed_models"> | null | undefined,
): string | number {
  if (!run) return "正在读取";
  return run.failed_models.length;
}
