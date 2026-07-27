import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  assessRecordCompleteness,
  deliveryRecordStatus,
  runRecordMarkdown,
  structuredRecordValue,
  type RecordCompletenessInput,
  type RunRecordExport
} from "../src/components/results/runRecordExport.ts";

const page = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const exportLogic = readFileSync(new URL("../src/components/results/runRecordExport.ts", import.meta.url), "utf8");

test("运行记录总览覆盖确认设置、实际执行、Agent、最佳模型与交付记录", () => {
  for (const text of ["运行记录总览", "用户确认的实验设置", "系统实际执行情况", "Agent 优化记录", "最佳模型记录", "实验交付记录"]) {
    assert.match(page, new RegExp(text));
  }
});

test("高级证据默认折叠且缺失证据解释为记录完整度问题", () => {
  assert.match(page, /<details className="studio-panel audit-raw-logs">/);
  for (const text of ["记录完整度", "缺少随机种子", "缺少切分指纹", "缺少数据指纹"]) {
    assert.match(page, new RegExp(text));
  }
  for (const status of ["完整", "部分缺失", "证据不足", "记录不可用"]) assert.match(exportLogic, new RegExp(status));
});

test("产品页面不提供复现任务、草案、预检或自动重跑入口", () => {
  for (const source of [page, detail]) {
    for (const text of ["一键复现", "创建复现草案", "运行复现预检", "创建复现实验"]) assert.doesNotMatch(source, new RegExp(text));
  }
});

test("Markdown 运行记录导出包含结构化章节且不称为复现清单", () => {
  const record: RunRecordExport = {
    schema_version: "1.0",
    record_type: "experiment_run_record",
    exported_at: "2026-07-27T00:00:00.000Z",
    sections: [{ title: "实验基本信息", values: { "Run ID": "run-1", "失败模型": ["svm"] } }]
  };
  const markdown = runRecordMarkdown(record);
  assert.match(markdown, /# 实验运行记录/);
  assert.match(markdown, /## 实验基本信息/);
  assert.match(markdown, /Run ID：run-1/);
  assert.doesNotMatch(markdown, /复现清单/);
});

test("页面提供 Markdown 与 JSON 两种运行记录下载", () => {
  assert.match(page, /下载运行记录 Markdown/);
  assert.match(page, /下载运行记录 JSON/);
  assert.match(page, /record_type: "experiment_run_record"/);
});

const completeInput: RecordCompletenessInput = {
  runAvailable: true,
  confirmedPlanAvailable: true,
  fieldSourceAndLockAvailable: true,
  executionModelsAvailable: true,
  validationAvailable: true,
  runStatusAvailable: true,
  logsAvailable: true,
  bestModelRecordAvailable: true,
  agentRecordAvailable: true,
  keyEvidenceMissingCount: 0
};

test("Confirmed Plan 缺失时记录完整度不能显示完整", () => {
  const value = assessRecordCompleteness({ ...completeInput, confirmedPlanAvailable: false });
  assert.equal(value.status, "证据不足");
  assert.match(value.reasons.join("；"), /缺少 Confirmed Plan/);
  assert.equal(value.areas.plan, "证据不足");
  assert.doesNotMatch(value.summary, /均满足当前完整度要求/);
});

test("字段来源或锁定信息缺失时记录完整度降级为部分缺失", () => {
  const value = assessRecordCompleteness({ ...completeInput, fieldSourceAndLockAvailable: false });
  assert.equal(value.status, "部分缺失");
  assert.match(value.reasons.join("；"), /字段来源或锁定信息不完整/);
  assert.equal(value.areas.plan, "部分缺失");
});

test("完整度模型统一生成分区状态、缺失项、摘要与下一步", () => {
  const value = assessRecordCompleteness({
    ...completeInput,
    agentRecordAvailable: false,
    keyEvidenceMissingCount: 1,
    keyEvidenceMissingItems: ["随机种子缺失：重新运行结果可能不完全一致。"],
  });
  assert.equal(value.status, "部分缺失");
  assert.equal(value.areas.run, "完整");
  assert.equal(value.areas.plan, "完整");
  assert.equal(value.areas.agent, "部分缺失");
  assert.equal(value.areas.delivery, "完整");
  assert.match(value.missingItems.join("；"), /随机种子缺失/);
  assert.ok(value.summary);
  assert.ok(value.nextStep);
});

test("非完整状态只通过条件分支显示关键证据完整文案", () => {
  assert.match(page, /completeness\.status === "完整" \? <p className="studio-note">关键运行证据均已记录。<\/p> : null/);
  assert.doesNotMatch(page, /missingEvidence\.length \?[\s\S]{0,200}关键运行证据均已记录/);
});

test("Fold Trial 与耗时只采用结构化值", () => {
  assert.equal(structuredRecordValue(5, true), 5);
  assert.equal(structuredRecordValue(undefined, true), "未在运行记录中结构化保存，可在高级证据中查看相关日志。");
  assert.equal(structuredRecordValue(undefined, false), "未记录");
  assert.match(page, /页面只把结构化字段作为正式运行记录；日志信息仅作为高级排查证据/);
});

test("空 Package 与 Preview 标识不进入默认交付记录", () => {
  const deliverySection = page.match(/\{ title: "实验交付记录".+?\},\n/)?.[0] ?? "";
  assert.doesNotMatch(deliverySection, /Package ID|Preview ID|package_id|preview_id|\{\}/);
  assert.equal(deliveryRecordStatus(null), "未生成");
  assert.equal(deliveryRecordStatus({ status: "created" }), "已生成");
  assert.equal(deliveryRecordStatus({ status: "failed" }), "生成失败");
  assert.equal(deliveryRecordStatus({ status: "missing_file" }), "文件缺失");
  assert.equal(deliveryRecordStatus({ status: "validation_failed" }), "校验失败");
});
