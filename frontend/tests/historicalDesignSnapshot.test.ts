import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const snapshot = readFileSync(new URL("../src/components/history/HistoricalExperimentSnapshot.tsx", import.meta.url), "utf8");
const steps = readFileSync(new URL("../src/components/StepPills.tsx", import.meta.url), "utf8");
const client = readFileSync(new URL("../src/api/client.ts", import.meta.url), "utf8");
const settings = readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");
const run = readFileSync(new URL("../src/pages/ExperimentRunPage.tsx", import.meta.url), "utf8");
const agentRun = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");

test("历史实验设计和详细方案使用可刷新深链接与所属 Run 快照", () => {
  assert.match(app, /#\\\/experiments\\\/\(\[\^\/\]\+\)\\\/\(\[\^\/\]\+\)/);
  assert.match(detail, /"design" \| "plan"/);
  assert.match(detail, /getExperimentDesignSnapshot\(runId\)/);
  assert.match(client, /\/design-snapshot/);
  assert.match(steps, /historicalRunId/);
  assert.match(steps, /\/experiments\/\$\{encodeURIComponent\(historicalRunId\)\}/);
});

test("历史快照明确只读并对旧证据缺失安全降级", () => {
  assert.match(snapshot, /历史快照 · 仅供查看/);
  assert.match(snapshot, /不能修改、重新确认或重复启动/);
  assert.match(snapshot, /无法恢复实验设计/);
  assert.match(snapshot, /limitations/);
  assert.match(snapshot, /readOnly/);
});

test("历史详细方案直接复用配置阶段方案页而不叠加统一详情壳", () => {
  assert.match(detail, /historical-workflow-page/);
  assert.match(detail, /if \(tab === "design" \|\| tab === "plan"\) return/);
  assert.match(snapshot, /<PlanProposalPanel/);
  assert.match(snapshot, /decisionsFromPlan/);
  assert.match(snapshot, /historical-plan-view/);
});

test("设置页保留可选分组、真实指标来源、渐进预算和自动授权语义", () => {
  assert.match(settings, /分组字段（可选）/);
  assert.match(settings, /不使用分组字段/);
  assert.match(settings, /系统推荐（将在详细方案中锁定）/);
  assert.match(settings, /value\.strength !== "advanced"/);
  assert.match(settings, /确认自动优化目标与授权范围/);
  assert.match(settings, /系统默认确认当前目标、预算和权限边界/);
  assert.doesNotMatch(settings, /考虑模型大小约束<\/label>/);
});

test("历史运行入口复用真实运行工作台且不会再次执行", () => {
  assert.match(app, /detail\?\.tab === "audit"[\s\S]*page: "run"/);
  assert.match(app, /<ExperimentRunPage navigate=\{navigate\} historicalRunId=/);
  assert.match(run, /getExperimentDesignSnapshot\(historicalRunId\)/);
  assert.match(run, /historicalSnapshot\.agent_session\?\.session_id/);
  assert.match(run, /<AgentRunWorkspace[\s\S]*readOnly/);
  assert.match(agentRun, /readOnly \|\|[\s\S]*!detail/);
  assert.match(agentRun, /!readOnly \? <button/);
});
