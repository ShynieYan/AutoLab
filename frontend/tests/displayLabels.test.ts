import assert from "node:assert/strict";
import test from "node:test";

import { capabilityLevelLabel, metricLabel, modelLabel, provenanceSourceLabel, runStageLabel, runStatusLabel, searchBudgetLabel, taskTypeLabel, validationLabel } from "../src/components/presentation/displayLabels.ts";

test("统一映射常见实验字段", () => {
  assert.equal(modelLabel("random_forest"), "随机森林分类器");
  assert.equal(metricLabel("macro_f1"), "宏平均 F1");
  assert.equal(taskTypeLabel("classification"), "分类");
  assert.equal(validationLabel("group_k_fold"), "分组 K 折交叉验证");
  assert.equal(validationLabel("leave_one_group_out"), "留一组交叉验证 / Leave-One-Group-Out");
  assert.equal(searchBudgetLabel("standard"), "标准");
});

test("统一映射状态、阶段、来源和能力等级", () => {
  assert.equal(runStatusLabel("COMPLETED"), "已完成");
  assert.equal(runStageLabel("starting_run"), "正在启动实验");
  assert.equal(provenanceSourceLabel("Confirmed Plan"), "已确认方案");
  assert.equal(capabilityLevelLabel("unknown"), "暂无信息");
});

test("主要展示对未知内部值使用安全兜底", () => {
  assert.equal(modelLabel("private_model_id"), "Private Model Id");
  assert.equal(metricLabel("private_metric"), "未知指标");
  assert.equal(runStageLabel("private_stage"), "阶段信息暂不可用");
  assert.equal(provenanceSourceLabel("private_source"), "其他来源");
});

test("执行模型使用Registry技术ID时仍显示完整中文名称", () => {
  assert.equal(modelLabel("decision_tree_classifier"), "决策树分类器");
  assert.equal(modelLabel("gaussian_nb"), "高斯朴素贝叶斯分类器");
  assert.equal(modelLabel("xgboost_classifier"), "XGBoost分类器");
});

test("后端中文模型名优先于内置映射", () => {
  assert.equal(modelLabel("random_forest", { random_forest: "随机森林分类器" }), "随机森林分类器");
});
