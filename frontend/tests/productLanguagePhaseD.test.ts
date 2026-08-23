import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { controlModeLabel } from "../src/components/presentation/displayLabels.ts";

const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");
const client = readFileSync(new URL("../src/api/client.ts", import.meta.url), "utf8");
const readme = readFileSync(new URL("../../README.md", import.meta.url), "utf8");

test("实验控制模式使用统一产品名称且协议值保持兼容", () => {
  assert.equal(controlModeLabel("ai_auto"), "AutoLab 自动设计");
  assert.equal(controlModeLabel("hybrid"), "AutoLab 辅助设计");
  assert.equal(controlModeLabel("expert"), "专家配置");
  assert.match(app, /PageKey/);
});

test("结果口径使用中文且部署代码 Preview 保留安全边界", () => {
  for (const label of ["数据集", "目标变量", "分组字段", "评价指标", "验证策略"]) assert.match(results, new RegExp(`label="${label}"`));
  for (const source of [results, detail]) {
    assert.match(source, /部署代码预览（Preview）/);
    assert.match(source, /未经过目标设备编译|未经过目标设备编译或设备性能验证/);
  }
});

test("README 使用统一版本表达且不可达占位入口已清理", () => {
  assert.match(readme, /AutoLab 0\.1\.0/);
  assert.doesNotMatch(readme, /P1\.7 实验交付主链|P2 Alpha-1/);
  for (const key of ["timeseries", "dataset-library"]) assert.doesNotMatch(app, new RegExp(`"${key}"`));
});

test("运行主链只保留已确认方案启动适配器", () => {
  assert.doesNotMatch(client, /export async function startRun\(/);
  assert.match(client, /export async function startConfirmedPlanRun\(/);
  assert.match(client, /JSON\.stringify\(\{ confirmed_plan_id: confirmedPlanId \}\)/);
});
