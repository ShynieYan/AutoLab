import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("Results 隐藏手动 LLM Proposal 主入口但保留协议组件", () => {
  const page = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
  const card = readFileSync(new URL("../src/components/results/LLMOptimizationProposalCard.tsx", import.meta.url), "utf8");
  assert.doesNotMatch(page, /LLMOptimizationProposalCard/);
  assert.doesNotMatch(page, /生成 LLM 优化建议/);
  assert.doesNotMatch(page, /LLM 优化建议 · 实验性/);
  assert.match(card, /OptimizationProposal V1/);
  assert.match(card, /Policy Gate/);
  assert.match(card, /下载 Proposal JSON/);
});

test("候选草稿后端客户端能力仍保留且不调用 Run 或 Agent", () => {
  const client = readFileSync(new URL("../src/api/client.ts", import.meta.url), "utf8");
  const functionBody = client.slice(client.indexOf("export async function createAdvisorCandidateDraft"));
  assert.match(functionBody, /confirmed_by_user: true/);
  assert.doesNotMatch(functionBody.split("\n")[0], /\/run\/start|\/api\/agent/);
});

test("Results 只保留四个一级 Tab", () => {
  const navigation = readFileSync(new URL("../src/components/results/resultNavigation.ts", import.meta.url), "utf8");
  for (const label of ["实验结论", "模型评估", "实验交付", "运行记录与审计"]) {
    assert.match(navigation, new RegExp(label));
  }
  assert.doesNotMatch(navigation, /AI 下一步建议|智能结论|AI 结果解读/);
});
