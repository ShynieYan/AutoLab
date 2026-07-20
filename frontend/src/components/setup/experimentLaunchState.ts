import type { SetupExecutionStatus } from "../../types/setupV2";

export type ConfirmedPlanNextAction = "start" | "view_run" | "view_results";

export type ConfirmedPlanActionPresentation = {
  action: ConfirmedPlanNextAction;
  label: string;
  disabled: boolean;
};

export function launchButtonLabel(status: SetupExecutionStatus, starting = false) {
  if (starting || status === "starting") return "正在启动实验...";
  if (status === "running") return "实验运行中";
  if (status === "completed") return "实验已完成";
  if (status === "failed") return "实验启动失败";
  return "开始实验";
}

export function canStartConfirmedPlan(status: SetupExecutionStatus, starting = false) {
  return status === "idle" && !starting;
}

export function confirmedPlanAction(
  status: SetupExecutionStatus,
  mode: "single_run" | "agent_optimization",
  starting = false,
  syncing = false,
  stateUnavailable = false,
): ConfirmedPlanActionPresentation {
  if (syncing) return { action: "view_run", label: "正在同步执行状态…", disabled: true };
  if (stateUnavailable) return { action: "view_run", label: "返回运行页刷新", disabled: false };
  if (starting) return { action: "view_run", label: mode === "agent_optimization" ? "正在创建授权…" : "正在启动实验…", disabled: true };
  if (status === "completed") return { action: "view_results", label: "查看实验结果", disabled: false };
  if (status === "failed") return { action: "view_run", label: "查看失败原因", disabled: false };
  if (status === "starting" || status === "running") return { action: "view_run", label: "返回运行", disabled: false };
  return {
    action: "start",
    label: mode === "agent_optimization" ? "确认授权并开始自主优化" : "开始实验",
    disabled: false,
  };
}

export function executionStatusFromAgentSession(status: string): SetupExecutionStatus {
  if (status === "completed") return "completed";
  if (status === "failed" || status === "cancelled") return "failed";
  if (status === "awaiting_authorization") return "starting";
  return "running";
}
