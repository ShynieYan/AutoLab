import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const sidebar = readFileSync(new URL("../src/components/ChatSidebar.tsx", import.meta.url), "utf8");
const history = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const resultsNavigation = readFileSync(new URL("../src/components/results/resultNavigation.ts", import.meta.url), "utf8");

test("统一实验详情只展示四个一级区域", () => {
  const primaryTabs = detail.slice(detail.indexOf("const tabs"), detail.indexOf("const assetSections"));
  for (const label of ["实验概览", "实验结果", "实验资产", "运行记录"]) assert.match(primaryTabs, new RegExp(label));
  for (const label of ["实验设计", "详细方案", "实验报告", "记录完整度", "Lineage 追溯", "模型交付包", "部署验证"]) assert.doesNotMatch(primaryTabs, new RegExp(label));
  assert.match(detail, /role="tablist" aria-label="实验资产"/);
});

test("旧资产深链接映射到实验资产内部区域", () => {
  for (const id of ["reports", "reproducibility", "lineage", "model-package", "deployment"]) assert.match(detail, new RegExp(`"${id}"`));
  assert.match(detail, /return "assets"/);
  assert.match(detail, /assetSectionForTab\(initialTab\)/);
  assert.match(detail, /selectAsset\(item\.id\)/);
  assert.match(detail, /tab === "advisor" \|\| tab === "intelligence"\) return "audit"/);
  for (const summary of ["查看原始 Lineage", "文件清单、Manifest 与技术哈希", "文件、校验值与 Preview 限制", "Compile Feedback", "技术日志（"]) assert.match(detail, new RegExp(summary.replace(/[（]/g, "\\（")));
});

test("设计方案保留只读路由且 Results 保持四个业务 Tab", () => {
  assert.match(detail, /if \(tab === "design" \|\| tab === "plan"\) return/);
  for (const label of ["实验结论", "模型评估", "实验交付", "运行记录与审计"]) assert.match(resultsNavigation, new RegExp(label));
});

test("导航减法后状态筛选由实验中心承接", () => {
  assert.doesNotMatch(sidebar, /sidebar-status-shortcuts/);
  assert.doesNotMatch(sidebar, /getExperimentNavigationSummary/);
  assert.doesNotMatch(sidebar, /mock-mode-pill/);
  assert.match(history, /aria-label="状态筛选"/);
  assert.match(history, /history\.pushState/);
});
