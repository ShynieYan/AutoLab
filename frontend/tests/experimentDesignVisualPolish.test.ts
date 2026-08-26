import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const settings = readFileSync(
  new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url),
  "utf8",
);
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("实验设置使用四段式工程化目录并隐藏控制模式三选一", () => {
  for (const label of ["数据定义", "模型与验证", "Agent 目标与预算", "高级设置"]) {
    assert.ok(settings.includes(label), `缺少设置目录：${label}`);
  }
  assert.doesNotMatch(settings, /ControlModeSelector/);
  assert.match(settings, /controlMode: ControlMode/);
});

test("特征范围名实一致且模型范围保留自动、全部与手动方式", () => {
  assert.match(settings, /aria-label="特征范围选择方式"/);
  assert.match(settings, /自动使用可用字段/);
  assert.doesNotMatch(settings, /使用全部特征/);
  assert.match(settings, /手动选择特征/);
  assert.match(settings, /已选择 \$\{selectedFeatures\.length\}/);
  assert.match(settings, /aria-label="模型范围选择方式"/);
  assert.match(settings, /自动推荐模型/);
  assert.match(settings, /使用全部可用模型/);
  assert.match(settings, /手动选择模型/);
  assert.match(settings, /model\.available/);
  assert.match(settings, /model\.excluded_reason/);
});

test("数据定义允许自动识别或兼容地覆盖任务类型", () => {
  assert.match(settings, /任务类型/);
  assert.match(settings, /自动识别（当前：\{taskTypeLabel\(inferredTask\)\}）/);
  assert.match(settings, /value="binary_classification"/);
  assert.match(settings, /value="multiclass_classification"/);
  assert.match(settings, /value="regression"/);
  assert.match(settings, /仅允许选择与目标数据兼容的任务/);
});

test("Agent 常用预算保持简洁，自定义强度才展示详细预算", () => {
  for (const label of [
    "性能优先",
    "稳定性优先",
    "少数类优先",
    "部署优先",
    "快速 · 2 轮 / 30 Trial",
    "标准 · 3 轮 / 100 Trial",
    "自定义",
  ]) {
    assert.ok(settings.includes(label), `缺少 Agent 设置：${label}`);
  }
  assert.match(settings, /value\.strength !== "advanced"/);
  assert.match(settings, /agent-budget-summary/);
  assert.match(settings, /agent-custom-budget-grid/);
  assert.match(settings, /4\.2 部署资源约束/);
  assert.match(settings, /className="advanced-compact-section agent-permission-details"/);
  assert.match(settings, /<details className="studio-panel setup-advanced-panel"/);
});

test("模型与验证使用清楚编号并区分单轮搜索深度和 Agent 总预算", () => {
  for (const label of ["2.1 核心实验参数", "2.2 特征范围", "2.3 模型范围"]) {
    assert.ok(settings.includes(label), `缺少模型与验证分区：${label}`);
  }
  assert.match(settings, /单轮搜索深度/);
  assert.match(settings, /控制每轮模型参数搜索范围；Agent 优化强度控制整个任务的总预算/);
});

test("优化目标使用紧凑且可访问的单选组，不改变原有状态写入", () => {
  for (const label of ["性能优先", "稳定性优先", "少数类优先", "部署优先"]) {
    assert.ok(settings.includes(label), `缺少优化目标：${label}`);
  }
  assert.match(settings, /role="radiogroup"/);
  assert.match(settings, /aria-label="优化目标"/);
  assert.match(settings, /type="radio"/);
  assert.match(settings, /name="optimization-template"/);
  assert.match(settings, /checked=\{value\.template === id\}/);
  assert.match(settings, /onChange=\{\(\) => selectTemplate\(id\)\}/);
  assert.match(settings, /className="optimization-target-indicator"/);
  assert.doesNotMatch(settings, /type="checkbox"[\s\S]{0,120}name="optimization-template"/);
});

test("优化目标使用小型方形勾选标识并在窄屏自动换行", () => {
  assert.match(styles, /\.optimization-target-indicator \{[\s\S]*width: 18px;[\s\S]*height: 18px;/);
  assert.match(styles, /\.optimization-target-indicator \{[\s\S]*border-radius: 4px;/);
  assert.match(styles, /\.optimization-target-radio \{[\s\S]*clip-path: inset\(50%\)/);
  assert.match(styles, /@media\(max-width:1100px\)\{\.optimization-template-grid,[\s\S]*repeat\(2,minmax\(0,1fr\)\)/);
  assert.match(styles, /@media\(max-width:720px\)\{\.optimization-template-grid,[\s\S]*grid-template-columns:1fr/);
});

test("Agent 搜索预算合入优化强度且仅自定义时展示输入", () => {
  const draft = settings.slice(settings.indexOf("function AgentDraftSettings"));
  const positions = ["3.1 优化目标", "3.2 优化强度"]
    .map((heading) => draft.indexOf(heading));
  assert.ok(positions.every((position) => position >= 0));
  assert.deepEqual([...positions].sort((a, b) => a - b), positions);
  assert.ok(settings.indexOf("<AgentDraftSettings") < settings.indexOf("4.2 部署资源约束"));
  assert.ok(settings.indexOf('<details className="studio-panel setup-advanced-panel"') < settings.indexOf("4.2 部署资源约束"));
  assert.match(settings, /value\.strength !== "advanced"/);
  assert.doesNotMatch(settings, /disabled=\{value\.strength !== "advanced"\}/);
  assert.doesNotMatch(settings, /3\.3 搜索预算|3\.4 运行时间限制/);
});

test("高级设置直接展示紧凑授权、执行方式和停止规则", () => {
  const advanced = settings.slice(settings.indexOf('<details className="studio-panel setup-advanced-panel"'));
  assert.match(advanced, /AgentPermissionSettings/);
  assert.match(advanced, /专家 \/ 调试：执行方式/);
  assert.match(advanced, /自动优化停止规则/);
  assert.match(settings, /className="compact-authorization-check"/);
  assert.match(settings, /className="compact-card-radio"/);
  assert.doesNotMatch(settings, /<details className="agent-permission-details">/);
  assert.doesNotMatch(settings, /<details className="single-run-entry">/);
});

test("2.x 与 3.x 小节标题复用统一标题和说明样式", () => {
  for (const heading of [
    "2.1 核心实验参数",
    "2.2 特征范围",
    "2.3 模型范围",
    "3.1 优化目标",
    "3.2 优化强度",
    "4 · 高级设置",
    "4.2 部署资源约束",
  ]) {
    const escaped = heading.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    assert.match(settings, new RegExp(`settings-section-title[^>]*>${escaped}|>${escaped}<[^>]*settings-section-title`));
  }
  assert.match(styles, /\.setup-v2-page \.settings-section-title \{/);
  assert.match(styles, /\.setup-v2-page \.settings-section-description \{/);
});

test("核心实验参数使用等高两列表单控件", () => {
  assert.match(settings, /className="settings-form-field"/);
  assert.match(styles, /grid-template-rows: auto 40px minmax\(36px, auto\)/);
  assert.match(styles, /\.settings-form-field input,[\s\S]*\.settings-form-field select \{[\s\S]*height: 40px/);
  assert.match(styles, /@media \(max-width: 760px\)[\s\S]*\.setup-v2-page \.studio-field-grid,[\s\S]*grid-template-columns: 1fr/);
});

test("Flash 与 RAM 使用一致的轻量资源卡并保留真实状态边界", () => {
  assert.match(settings, /resource-limit-card/);
  assert.match(settings, /Flash：模型存储大小上限/);
  assert.match(settings, /RAM：模型运行占用上限/);
  assert.match(settings, /className="resource-enable-toggle"/);
  assert.match(settings, /checked=\{enabled\}/);
  assert.match(settings, /onEnabled\(event\.target\.checked\)/);
  assert.match(settings, /当前暂不支持 RAM 实测，因此不会作为训练或部署过滤条件/);
  assert.doesNotMatch(settings, /RAM：模型运行占用上限[\s\S]{0,300}<input type="checkbox" disabled/);
  assert.match(styles, /\.resource-limit-card \{[\s\S]*height: 100%/);
  assert.match(styles, /\.resource-enable-toggle input \{[\s\S]*width: 16px;[\s\S]*height: 16px/);
});

test("高级设置保留原生折叠语义并使用自定义右侧 chevron", () => {
  assert.match(settings, /<details className="studio-panel setup-advanced-panel"/);
  assert.match(settings, /<summary>/);
  assert.match(settings, /className="advanced-summary-copy"/);
  assert.match(settings, /className="advanced-summary-chevron" aria-hidden="true"/);
  assert.match(settings, /AgentPermissionSettings/);
  assert.match(settings, /专家 \/ 调试：执行方式/);
  assert.match(styles, /\.setup-advanced-panel > summary::marker \{[\s\S]*display: none/);
  assert.match(styles, /\.setup-advanced-panel > summary::-webkit-details-marker \{[\s\S]*display: none/);
  assert.match(styles, /\.advanced-summary-chevron \{[\s\S]*transform: rotate\(-45deg\)/);
  assert.match(styles, /\.setup-advanced-panel\[open\] > summary \.advanced-summary-chevron \{[\s\S]*transform: rotate\(45deg\)/);
});

test("核心字段桌面双列、小屏单列且长选项列表可滚动", () => {
  assert.match(
    styles,
    /\.setup-v2-page \.studio-field-grid,[\s\S]*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/,
  );
  assert.match(styles, /\.compact-option-list,[\s\S]*overflow-y: auto/);
  assert.match(
    styles,
    /@media \(max-width: 760px\)[\s\S]*\.setup-v2-page \.studio-field-grid,[\s\S]*grid-template-columns: 1fr/,
  );
});

test("运行后实验设计保持正常可读但控件继续禁用", () => {
  assert.match(settings, /disabled=\{readOnly\}/);
  assert.match(styles, /\.setup-readonly-fieldset:disabled \{[\s\S]*opacity: 1/);
  assert.match(
    styles,
    /\.setup-readonly-fieldset:disabled input,[\s\S]*-webkit-text-fill-color: var\(--ux-text\)/,
  );
  assert.match(
    styles,
    /\.setup-readonly-fieldset:disabled button \{[\s\S]*opacity: 0\.62/,
  );
});
