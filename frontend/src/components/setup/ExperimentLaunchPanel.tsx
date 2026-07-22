import { AlertTriangle, BarChart3, Play, Rocket, ShieldCheck } from "lucide-react";

import type { ConfirmedSetupPlan, ExecutionMode, SetupExecutionStatus } from "../../types/setupV2";
import { confirmedPlanAction } from "./experimentLaunchState";

export function ExperimentLaunchPanel({ confirmedPlan, executionMode, executionStatus, starting, syncing, stateUnavailable, onStart, onOptimize, onViewRun, onViewResults }: {
  confirmedPlan: ConfirmedSetupPlan;
  executionMode: ExecutionMode;
  executionStatus: SetupExecutionStatus;
  starting: boolean;
  syncing?: boolean;
  stateUnavailable?: boolean;
  onStart: () => void;
  onOptimize: () => void;
  onViewRun: () => void;
  onViewResults: () => void;
}) {
  const presentation = confirmedPlanAction(executionStatus, executionMode, starting, syncing, stateUnavailable);
  const handlePrimaryAction = presentation.action === "view_results"
    ? onViewResults
    : presentation.action === "view_run"
      ? onViewRun
      : executionMode === "single_run" ? onStart : onOptimize;
  const ActionIcon = presentation.action === "view_results"
    ? BarChart3
    : executionStatus === "failed" ? AlertTriangle : executionMode === "single_run" ? Play : Rocket;
  return <section className="studio-panel experiment-launch-panel" aria-labelledby="experiment-launch-title">
    <div className="launch-heading">
      <div className="launch-icon"><Rocket size={24}/></div>
      <div><span className="studio-kicker">确认回执</span><h2 id="experiment-launch-title">方案已确认</h2><p>第 {confirmedPlan.revision} 版 · {new Date(confirmedPlan.confirmed_at).toLocaleString("zh-CN", { hour12: false })}</p></div>
      <span className="launch-ready"><ShieldCheck size={15}/>不可变快照已生成</span>
    </div>
    <div className="launch-footer"><div><strong>方案编号：{confirmedPlan.plan_id}</strong><span>{executionMode === "single_run" ? "专家模式：仅运行一次，不进行 Agent 优化" : "默认模式：自动优化任务"}</span></div><div className="studio-actions"><button className="primary-button large" type="button" disabled={presentation.disabled} onClick={handlePrimaryAction}><ActionIcon size={17}/>{presentation.label}</button></div></div>
  </section>;
}
