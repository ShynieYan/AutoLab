import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("设置页提供两套 Agent 优化模式和安全边界", () => {
  const settings = readFileSync(new URL("../src/pages/SettingsPage.tsx", import.meta.url), "utf8");
  assert.match(settings, /规则自动优化/);
  assert.match(settings, /DeepSeek 辅助自动优化/);
  assert.match(settings, /agent_optimization_mode/);
  assert.match(settings, /不会发送原始 CSV 行、模型文件、密钥、本地路径或完整日志/);
  assert.match(settings, /不能修改 Target \/ Group \/ Metric \/ Validation/);
});

test("实验设置只读显示当前全局 Agent 模式", () => {
  const setup = readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");
  assert.match(setup, /当前优化模式/);
  assert.match(setup, /getLLMSettings/);
});

test("Run 使用中文产品文案展示每轮 DeepSeek 过程、采纳和回退记录", () => {
  const run = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
  assert.match(run, /Agent 优化模式/);
  assert.match(run, /DeepSeek 建议与采纳记录/);
  assert.match(run, /Proposal ID/);
  assert.match(run, /是否生成建议/);
  assert.match(run, /安全检查通过/);
  assert.match(run, /是否被 Agent 自动采纳/);
  assert.match(run, /是否回退规则 Agent/);
  assert.match(run, /no_matching_safe_candidate/);
  assert.match(run, /DeepSeek 建议未匹配本轮规则安全候选动作/);
  assert.match(run, /DeepSeek 返回格式异常，未生成可采纳的结构化建议/);
  assert.match(run, /lineageEventPresentation/);
  assert.match(run, /最终采用/);
  assert.match(run, /是否被 Agent 自动采纳/);
  assert.match(run, /已回退规则自动优化/);
});

test("Results 和运行记录导出包含模式及 LLM 采纳证据", () => {
  const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
  assert.match(results, /本次优化模式/);
  assert.match(results, /agent_optimization_mode/);
  assert.match(results, /llm_provider/);
  assert.match(results, /proposal_id/);
  assert.match(results, /accepted_deltas/);
  assert.match(results, /rejected_deltas/);
  assert.match(results, /policy_gate_result/);
  assert.match(results, /fallback_reason/);
  assert.match(results, /not_adopted_reason/);
  assert.match(results, /accepted_delta_count/);
  assert.match(results, /rejected_delta_count/);
  assert.match(results, /final_decision_source/);
  assert.match(results, /llm_called/);
  assert.match(results, /adopted_by_agent/);
  assert.match(results, /Proposal JSON 高级证据/);
  assert.match(results, /getExperimentSuggestions/);
  assert.match(results, /DeepSeek 决策摘要/);
  assert.match(results, /是否通过安全检查/);
  assert.match(results, /未采纳或回退原因/);
  assert.match(results, /advanced_evidence/);
  assert.doesNotMatch(results, /"运行日志摘要": logs/);
});

test("详细方案显示优化模式且运行后优先使用 Session 模式快照", () => {
  const plan = readFileSync(new URL("../src/pages/AgentPlanPage.tsx", import.meta.url), "utf8");
  assert.match(plan, /当前优化模式/);
  assert.match(plan, /getLLMSettings/);
  assert.match(plan, /setAgentMode\(detail\.session\.agent_optimization_mode\)/);
  assert.match(plan, /不调用 DeepSeek/);
});
