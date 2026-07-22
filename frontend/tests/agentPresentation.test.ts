import assert from "node:assert/strict";
import test from "node:test";
import { actorLabel, agentActionLabel, agentStatusLabel, agentViewState, allowedActionsForFields, decisionReasonLabel, lockedFieldLabel, mutableFieldLabel, performanceSeries, permissionResultLabel, roundEndReasonLabel, stopReasonDetail, stopReasonLabel } from "../src/components/agent/agentPresentation.ts";
import type { AgentSessionDetail } from "../src/types/p0.ts";

test("Agent中文状态、权限和停止原因展示", () => {
  assert.equal(agentStatusLabel("running"), "优化中");
  assert.equal(stopReasonLabel("goal_achieved"), "实验目标已达到");
  assert.equal(stopReasonDetail("goal_achieved", 1), "基线实验已达到性能目标，无需继续优化。");
  assert.equal(stopReasonDetail("budget_exhausted", 3, ["limit=max_rounds"]), "已达到最多 3 轮限制，自动优化停止。");
  assert.equal(stopReasonDetail("budget_exhausted", 1), "预算不足，自动优化停止。");
  assert.equal(stopReasonDetail("no_meaningful_improvement", 3), "连续 2 轮无明显提升，自动优化停止。");
  assert.equal(stopReasonDetail("no_valid_action", 2), "未发现可执行的下一轮优化动作。");
  assert.equal(agentActionLabel("expand_model_search_space"), "扩大模型参数搜索范围");
  assert.equal(agentActionLabel("narrow_model_search_space"), "收窄模型参数搜索范围");
  assert.equal(agentActionLabel("reduce_model_complexity"), "降低模型复杂度");
  assert.equal(agentActionLabel("increase_model_complexity"), "提高模型复杂度");
  assert.equal(mutableFieldLabel.models, "模型范围");
  assert.equal(lockedFieldLabel.target, "目标变量");
  assert.equal(agentActionLabel("expand_search_space"), "扩大搜索预算档位");
  assert.equal(roundEndReasonLabel("candidate_rejected"), "保留当前最佳方案");
  assert.equal(permissionResultLabel("allowed"), "已授权");
  assert.equal(actorLabel("rule_agent"), "规则型 Agent");
  assert.deepEqual(allowedActionsForFields(["models"]), ["establish_baseline", "remove_low_value_model", "expand_model_candidates"]);
});

test("Agent授权后保持等待启动，运行和结果状态不混淆", () => {
  assert.equal(agentViewState("awaiting_authorization"), "setup");
  assert.equal(agentViewState("authorized"), "waiting_start");
  assert.equal(agentViewState("running"), "running");
  assert.equal(agentViewState("completed"), "result");
  assert.equal(agentViewState("failed"), "result");
  assert.equal(agentStatusLabel("authorized"), "已授权，等待启动");
});

test("性能变化只使用真实Round候选结果", () => {
  const detail = { rounds: [
    { round_id: "r1", round_number: 1, status: "completed", round_objective: "基线", run_id: "run1", decision_ids: [], action_ids: [], became_current_best: true, end_reason: "candidate_promoted", candidate_ref: { reference_id: "ref1", round_id: "r1", run_id: "run1", model_id: "rf", metric: "f1", primary_score: .8, cv_std: .02, required_objectives_satisfied: true }, comparison_result: null },
    { round_id: "r2", round_number: 2, status: "failed", round_objective: "失败", run_id: null, decision_ids: [], action_ids: [], became_current_best: false, end_reason: "run_failed", candidate_ref: null, comparison_result: null }
  ] } as AgentSessionDetail;
  assert.deepEqual(performanceSeries(detail), [{ round: 1, score: .8, model: "随机森林", promoted: true }]);
  assert.deepEqual(performanceSeries(null), []);
});

test("Agent未知协议字段使用安全展示而不直接泄漏", () => {
  assert.equal(agentStatusLabel("private_status"), "未知状态");
  assert.equal(agentActionLabel("private_action"), "未识别的优化动作");
  assert.equal(decisionReasonLabel("private_reason"), "优化决策已记录");
});
