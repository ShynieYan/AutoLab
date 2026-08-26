import assert from "node:assert/strict";
import test from "node:test";

import {
  agentRunHeadline,
  buildAgentRunStages,
  decisionSourcePresentation,
  metricChangePresentation,
  objectiveStatePresentation,
  roundDecisionPresentation,
} from "../src/components/run/agentRunPresentation.ts";
import type {
  AgentRound,
  AgentSessionDetail,
  ExperimentRunStatus,
} from "../src/types/p0.ts";

const reference = {
  reference_id: "ref-1",
  round_id: "round-1",
  run_id: "run-1",
  model_id: "knn_classifier",
  metric: "macro_f1",
  primary_score: 0.6284,
  cv_std: 0.01,
  required_objectives_satisfied: false,
};

function round(overrides: Partial<AgentRound> = {}): AgentRound {
  return {
    round_id: "round-1",
    round_number: 1,
    status: "completed",
    round_objective: "建立基线",
    run_id: "run-1",
    decision_ids: [],
    action_ids: [],
    became_current_best: true,
    trials_consumed: 10,
    runtime_minutes: 1,
    end_reason: "candidate_promoted",
    candidate_ref: reference,
    comparison_result: null,
    llm_guidance: null,
    ...overrides,
  };
}

function detail(rounds: AgentRound[], status = "completed"): AgentSessionDetail {
  return {
    session: {
      session_id: "session-1",
      session_version: 1,
      status,
      confirmed_plan_id: "plan-1",
      agent_optimization_mode: "rule_based",
      llm_provider: null,
      llm_model: null,
      llm_actions_adopted: 0,
      llm_consecutive_failures: 0,
      llm_guidance_disabled: false,
      goal: {
        goal_id: "goal-1",
        revision: 1,
        research_purpose: "test",
        optimization_template: "performance",
        dataset_ref: { dataset_id: "dataset-1", dataset_version: "1", target: "y", group: null },
        objectives: [{ objective_id: "f1", metric: "macro_f1", operator: ">=", target_value: null, priority: "primary", tolerance: 0, aggregation: "mean", reason: "compare" }],
        minimum_primary_delta: 0.005,
      },
      authorization: {
        authorization_id: "auth-1",
        approval_policy: "auto",
        control_mode: "agent",
        permission_envelope: { mutable_fields: [], locked_fields: [], allowed_actions: [], prohibited_actions: [] },
        budget_grant: { max_rounds: 3, max_total_trials: 100, max_runtime_minutes: 120, max_consecutive_failures: 2 },
      },
      baseline_ref: reference,
      current_best_ref: rounds.some((item) => item.candidate_ref) ? reference : null,
      current_round_id: rounds.at(-1)?.round_id ?? null,
      round_ids: rounds.map((item) => item.round_id),
      budget_consumption: { rounds_used: rounds.length, trials_used: 10, runtime_minutes: 1, peak_memory_kb: null, consecutive_failures: 0 },
      stop_resolution: status === "completed" ? { primary_reason: "no_valid_action", secondary_reasons: [], terminal: true, evidence: [] } : null,
      created_at: "2026-08-24T00:00:00Z",
    },
    rounds,
    decisions: [],
    actions: [],
    candidate_plans: [],
    executable_plans: [],
    lineage: [],
  };
}

test("运行概览区分执行状态、目标状态和无目标优化状态", () => {
  assert.equal(agentRunHeadline("completed", true), "运行完成，已保留本次搜索中的最优候选");
  assert.equal(agentRunHeadline("completed", false), "运行结束，未产生可用候选");
  assert.equal(agentRunHeadline("cancelled", true), "实验运行已取消");
  assert.deepEqual(objectiveStatePresentation(false, false, "completed"), { label: "优化状态", value: "模型搜索已完成" });
  assert.deepEqual(objectiveStatePresentation(true, false, "completed"), { label: "目标状态", value: "未达到目标阈值" });
  assert.deepEqual(objectiveStatePresentation(true, true, "completed"), { label: "目标状态", value: "已达到目标阈值" });
});

test("指标变化覆盖基线、改善、阈值不足和无可比较结果", () => {
  assert.equal(metricChangePresentation(round(), 0.005), "建立基线");
  assert.equal(metricChangePresentation(round({ round_number: 2, comparison_result: null }), 0.005), "无可比较结果");
  const comparable = { comparable: true, primary_delta: 0.003, promotion_decision: "keep", reasons: [], template: "performance" as const, deployment_friendly: false, guardrails: [] };
  assert.equal(metricChangePresentation(round({ round_number: 2, comparison_result: comparable }), 0.005), "改善 0.0030，未达到 0.0050 的最小有效提升");
  assert.equal(metricChangePresentation(round({ round_number: 2, comparison_result: { ...comparable, primary_delta: 0.01 } }), 0.005), "改善 0.0100");
});

test("轮次决策和实际来源不把 DeepSeek 模式误写成已采用", () => {
  assert.equal(roundDecisionPresentation(round()), "设为当前最优候选");
  const guidance = {
    llm_called: true,
    proposal_generated: true,
    proposal_id: "proposal-1",
    proposal_summary: ["扩大搜索范围"],
    policy_gate_result: { passed: true, rejection_reasons: [] },
    accepted_deltas: [],
    rejected_deltas: [],
    accepted_delta_count: 0,
    rejected_delta_count: 0,
    adopted_by_agent: false,
    not_adopted_reason: "no_matching_safe_candidate",
    fallback_reason: null,
    rule_fallback: true,
    final_decision_source: "rule_fallback" as const,
    candidate_delta: null,
  };
  assert.equal(decisionSourcePresentation(round({ round_number: 2, llm_guidance: guidance })), "规则自动优化（DeepSeek 建议未采用）");
});

test("六阶段名称固定且部分模型失败使用受控状态", () => {
  const rounds = [round()];
  const run: ExperimentRunStatus = {
    experiment_id: "experiment-1",
    status: "completed",
    current_stage: "completed",
    current_model: null,
    completed_models: ["knn", "logistic"],
    failed_models: ["svm"],
    log_lines: [],
  };
  const stages = buildAgentRunStages(detail(rounds), { "round-1": run }, false);
  assert.deepEqual(stages.map((item) => item.name), ["数据准备", "特征处理", "模型训练", "结果评估", "自动优化", "交付准备"]);
  assert.deepEqual(stages[2], { name: "模型训练", status: "部分完成", result: "2 个候选训练成功，1 个训练失败", tone: "partial" });
  assert.deepEqual(stages[5], { name: "交付准备", status: "已就绪", result: "当前最优候选已就绪", tone: "ready" });
});
