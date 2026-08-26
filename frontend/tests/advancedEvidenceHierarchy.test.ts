import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const run = readFileSync(new URL("../src/pages/ExperimentRunPage.tsx", import.meta.url), "utf8");
const agent = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
const settings = readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");

test("技术证据在结果、资产与运行记录中保持默认折叠", () => {
  for (const source of [detail, results]) assert.match(source, /<details className="[^\"]*audit-raw-logs/);
  assert.match(results, /Compile Feedback JSON/);
  assert.match(results, /Agent Action 原始事件/);
  assert.match(results, /Lineage 原始事件/);
  assert.match(run, /<details className="studio-panel run-evidence-hub">/);
  assert.match(agent, /<summary>高级运行证据<\/summary>/);
  for (const label of ["原始训练日志", "Agent 决策链", "运行环境与预算"])
    assert.match(agent, new RegExp(`<span>${label}<\\/span>`));
  assert.equal((agent.match(/<details className="agent-evidence-disclosure">/g) ?? []).length, 3);
  assert.doesNotMatch(agent, /agent-evidence-disclosure" open/);
});

test("部署资源约束位于高级设置且保留原有字段处理", () => {
  const advancedAt = settings.indexOf('<details className="studio-panel setup-advanced-panel"');
  const resourceAt = settings.indexOf("4.2 部署资源约束");
  assert.ok(advancedAt >= 0 && resourceAt > advancedAt);
  assert.match(settings, /flash_limit_enabled/);
  assert.match(settings, /flash_limit_kb/);
  assert.match(settings, /ram_limit_enabled: false/);
  assert.match(settings, /onToggle=\{\(event\) => setAdvancedOpen\(event\.currentTarget\.open\)\}/);
});
