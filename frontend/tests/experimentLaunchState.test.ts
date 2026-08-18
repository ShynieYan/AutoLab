import assert from "node:assert/strict";
import test from "node:test";

import {
  canStartConfirmedPlan,
  confirmedPlanAction,
  executionStatusFromAgentSession,
  launchButtonLabel,
  runBelongsToConfirmedPlan,
} from "../src/components/setup/experimentLaunchState.ts";

test("只有尚未启动的确认方案显示可用启动按钮", () => {
  assert.equal(canStartConfirmedPlan("idle"), true);
  assert.equal(canStartConfirmedPlan("starting"), false);
  assert.equal(canStartConfirmedPlan("running"), false);
  assert.equal(canStartConfirmedPlan("completed"), false);
  assert.equal(canStartConfirmedPlan("failed"), false);
});

test("启动按钮按执行状态显示中文反馈", () => {
  assert.equal(launchButtonLabel("idle"), "开始实验");
  assert.equal(launchButtonLabel("starting"), "正在启动实验...");
  assert.equal(launchButtonLabel("running"), "实验运行中");
  assert.equal(launchButtonLabel("completed"), "实验已完成");
  assert.equal(launchButtonLabel("failed"), "实验启动失败");
});

test("自主优化方案在执行后只提供查看操作，不再提供重复授权", () => {
  assert.deepEqual(confirmedPlanAction("idle", "agent_optimization"), {
    action: "start", label: "启动自动优化任务", disabled: false,
  });
  assert.deepEqual(confirmedPlanAction("running", "agent_optimization"), {
    action: "view_run", label: "返回运行", disabled: false,
  });
  assert.deepEqual(confirmedPlanAction("completed", "agent_optimization"), {
    action: "view_results", label: "查看实验结果", disabled: false,
  });
  assert.deepEqual(confirmedPlanAction("failed", "agent_optimization"), {
    action: "view_run", label: "查看失败原因", disabled: false,
  });
  assert.deepEqual(confirmedPlanAction("idle", "agent_optimization", false, true), {
    action: "view_run", label: "正在同步执行状态…", disabled: true,
  });
  assert.deepEqual(confirmedPlanAction("idle", "agent_optimization", false, false, true), {
    action: "view_run", label: "返回运行页刷新", disabled: false,
  });
});

test("Agent会话状态恢复为Setup执行状态并保持终态", () => {
  assert.equal(executionStatusFromAgentSession("awaiting_authorization"), "starting");
  assert.equal(executionStatusFromAgentSession("authorized"), "running");
  assert.equal(executionStatusFromAgentSession("running"), "running");
  assert.equal(executionStatusFromAgentSession("completed"), "completed");
  assert.equal(executionStatusFromAgentSession("failed"), "failed");
  assert.equal(executionStatusFromAgentSession("cancelled"), "failed");
});

test("运行证据只锁定其所属的已确认方案", () => {
  assert.equal(
    runBelongsToConfirmedPlan("plan-current", null, {
      plan_id: "plan-previous",
      run_id: "run-previous",
    }),
    false,
  );
  assert.equal(
    runBelongsToConfirmedPlan("plan-current", null, {
      plan_id: "plan-current",
      run_id: "run-current",
    }),
    true,
  );
  assert.equal(
    runBelongsToConfirmedPlan("plan-current", "run-current", {
      plan_id: null,
      run_id: "run-current",
    }),
    true,
  );
});
