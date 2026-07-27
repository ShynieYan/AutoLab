import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  agentModeLabel,
  fallbackNotice,
  providerConnectionLabel,
} from "../src/components/settings/settingsPresentation.ts";
import type { LLMSettings } from "../src/types/p0.ts";

const settingsPage = readFileSync(new URL("../src/pages/SettingsPage.tsx", import.meta.url), "utf8");
const resultsPage = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");

function settings(overrides: Partial<LLMSettings> = {}): LLMSettings {
  return {
    provider_type: "deepseek_glm",
    base_url: "https://api.deepseek.com",
    model: "deepseek-chat",
    api_key_configured: true,
    timeout_seconds: 30,
    enabled: true,
    privacy_mode: true,
    last_connection_status: "available",
    last_connection_error: null,
    updated_at: "2026-07-28T00:00:00Z",
    effective_mode: "llm",
    agent_optimization_mode: "llm_guided",
    agent_mode_effective: "llm_guided",
    ...overrides,
  };
}

test("连接可用且 DeepSeek 模式实际生效时不显示回退警告", () => {
  assert.equal(fallbackNotice(settings(), "llm_guided"), null);
  assert.doesNotMatch(settingsPage, /LLM 不可用，已回退规则模式/);
});

test("LLM 未配置或连接不可用时显示明确回退原因", () => {
  assert.match(
    fallbackNotice(settings({
      provider_type: "disabled",
      enabled: false,
      model: "",
      effective_mode: "rule_fallback",
      agent_mode_effective: "rule_fallback",
    }), "llm_guided") ?? "",
    /尚未完整配置/,
  );
  assert.match(
    fallbackNotice(settings({
      last_connection_status: "unavailable",
      last_connection_error: "认证失败",
      effective_mode: "rule_fallback",
      agent_mode_effective: "rule_fallback",
    }), "llm_guided") ?? "",
    /连接不可用.*认证失败/,
  );
});

test("设置页只使用一个实际生效状态标题并区分四类信号", () => {
  assert.equal((settingsPage.match(/当前实际生效：/g) ?? []).length, 1);
  assert.match(settingsPage, /用户选择：/);
  assert.match(settingsPage, /Provider \/ Model \/ 连接状态/);
  assert.match(settingsPage, /fallbackNotice/);
  assert.equal(agentModeLabel("rule_based"), "规则自动优化");
  assert.equal(agentModeLabel("llm_guided"), "DeepSeek 辅助自动优化");
  assert.equal(agentModeLabel("rule_fallback"), "规则自动优化（已发生规则回退）");
  assert.equal(providerConnectionLabel("available"), "连接可用");
});

test("Results Tab 具备基本 ARIA 语义和关联关系", () => {
  for (const pattern of [
    /role="tablist"/,
    /role="tab"/,
    /aria-selected=/,
    /aria-controls=/,
    /role="tabpanel"/,
    /aria-labelledby=/,
  ]) assert.match(resultsPage, pattern);
});

test("普通运行记录使用中文枚举且未恢复被禁止入口", () => {
  for (const text of [
    'completed: "已完成"',
    'rule_based: "规则自动优化"',
    'llm_guided: "DeepSeek 辅助自动优化"',
    'rule_fallback: "已回退规则自动优化"',
    'policy_passed: "安全检查通过"',
    "DeepSeek 建议中没有可被 Agent 采纳的动作",
    "DeepSeek 建议未匹配本轮规则安全候选动作",
    "DeepSeek 返回格式异常，系统已安全回退",
    '"最佳参数"',
    '<span className="studio-kicker">运行记录</span>',
  ]) assert.match(resultsPage, new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  for (const forbidden of ["AI 下一步建议", "智能结论", "手动 LLM 优化建议"]) {
    assert.doesNotMatch(resultsPage, new RegExp(forbidden));
  }
});
