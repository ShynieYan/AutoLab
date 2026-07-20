# P0.5 Improvement Backlog

本文基于 PRD v2、UI Guidelines v0.9、P0 实际功能清单、P0 人工验收记录、P0 页面截图文档，以及当前 `frontend` / `backend` 代码整理。

本阶段原则：

- P0.5 只修正 P0 mock 主流程的产品体验、状态逻辑和页面一致性。
- 不把真实数据解析、真实训练、真实报告、真实数据集仓库、LLM 接入列为 P0.5 必做。
- UI 问题和真实功能问题分开记录。
- 所有改动都必须保持 P0 mock 流程可跑通：Home -> Setup -> Agent Plan -> Run -> Results。

## A. Blocker：阻断流程的问题

### A-01 新建实验不清空旧 workflow state

- 页面：Sidebar / 全局流程 / Home / Setup
- 问题描述：点击 `AutoML Lab` 或 `开启新实验` 只执行 `navigate("home")`，不会清空 `workflowStore` 中的 `dataset`、`draft`、`plan`、`runStatus`、`result`。用户再次进入 Setup 或后续页面时，可能继续看到旧实验状态。
- 用户影响：无法可靠重新开始一次干净实验；旧 plan/result 可能污染新实验，属于状态阻断。
- 当前实现情况：`frontend/src/components/ChatSidebar.tsx` 中品牌和新实验按钮只导航首页；`frontend/src/stores/workflowStore.ts` 只有单项 set 方法，没有 `reset()`；`frontend/src/app/App.tsx` 只维护 `page` 内存态。
- 建议修改方式：新增 `workflowStore.reset()`；`AutoML Lab` 和 `开启新实验` 均回到 `home` 并清空 workflow state。若当前已有 draft/plan/run/result，可在 P0.5 简化为直接清空，不必实现草稿持久化；如要回应人工验收第 7 条，可显示“当前 P0 不保存草稿”的轻提示。
- 涉及文件：`frontend/src/stores/workflowStore.ts`、`frontend/src/components/ChatSidebar.tsx`、必要时 `frontend/src/app/App.tsx`
- 验收标准：在 Setup 上传文件并生成 plan 后，点击 `开启新实验`，回到 `Start a new experiment` 首页；再次点击 `Feature Table AutoML` 进入 Setup 时无旧 dataset、target、features、plan、run/result 状态。
- 建议阶段：P0.5 Batch 1，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：会影响状态初始化，但应保持 mock 主流程可重新完整跑通

### A-02 已运行/已完成状态下仍可从步骤导航返回修改 Setup / Agent Plan

- 页面：StepPills / Setup / Agent Plan / Run / Results
- 问题描述：人工验收指出运行中或已完成实验不应允许修改 Setup 和 Agent Plan；当前 `StepPills` 和 sidebar 最近实验可导航到 `feature`、`plan` 等页面，页面没有只读锁定。
- 用户影响：用户可能误以为修改会影响已运行结果，但实际 Run/Results 仍来自固定 mock，造成状态语义混乱。
- 当前实现情况：`frontend/src/components/StepPills.tsx` 可切换步骤；`AgentPlanPage` 的本地 task/metric/validation/models 可改；`FeatureExperimentPage` 没有根据 `runStatus` 锁定表单。
- 建议修改方式：P0.5 先做前端状态锁：当 `runStatus.status` 为 `running` 或 `completed` 时，Setup 和 Agent Plan 表单控件只读/禁用；返回按钮仍可看页面，但明确显示状态标签。草稿阶段允许修改。
- 涉及文件：`frontend/src/components/StepPills.tsx`、`frontend/src/pages/FeatureExperimentPage.tsx`、`frontend/src/pages/AgentPlanPage.tsx`、`frontend/src/stores/workflowStore.ts`
- 验收标准：启动 Run 后返回 Setup/Agent Plan，关键配置控件禁用；已完成后同样不可改；新建实验 reset 后恢复可编辑。
- 建议阶段：P0.5 Batch 1，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：轻微影响，只改变运行后可编辑性，不改变 API

### A-03 Agent Plan 修改未传递到 Run / Results

- 页面：Agent Plan / Run / Results
- 问题描述：Agent Plan 页面中 task、metric、validation、models 的修改只保存在页面 local state，点击开始实验只提交 `plan.plan_id`；Run 和 Results 仍显示后端固定 mock 内容。
- 用户影响：用户确认的实验计划与运行/结果不一致，是核心产品信任问题。
- 当前实现情况：`AgentPlanPage.tsx` 中 `taskType`、`metric`、`validation`、`models` 不写回 `workflowStore.plan`；`startExperiment(plan.plan_id)` 只传 plan id；`routes_experiment.py`、`routes_results.py` 返回固定 mock。
- 建议修改方式：P0.5 不做真实训练，但应让 mock Run/Results 反映用户确认的计划。前端可在确认前生成一个 `confirmedPlan` 写回 store；Run 页面从 store 展示 metric/validation/models；Results 可基于 store 的 confirmed plan 做 mock leaderboard 过滤或文案映射。若需要后端一致性，可扩展 mock API 接收确认后的 plan snapshot，但不是必须。
- 涉及文件：`frontend/src/pages/AgentPlanPage.tsx`、`frontend/src/pages/ExperimentRunPage.tsx`、`frontend/src/pages/ExperimentResultPage.tsx`、`frontend/src/stores/workflowStore.ts`、可选 `backend/app/api/routes_experiment.py`、`backend/app/api/routes_results.py`、`backend/app/schemas/p0.py`
- 验收标准：在 Agent Plan 将 metric 改为 `Balanced Accuracy`、validation 改为 `K-Fold`、删除 `SVM` 后开始运行，Run 和 Results 显示的计划摘要、日志和排行榜均不再显示被删除模型，并显示用户选择的 metric/validation。
- 建议阶段：P0.5 Batch 1，P0 Freeze 前必须完成
- 是否涉及后端：可不涉及；若追求 API mock 一致性则涉及
- 是否会影响现有 mock 流程：会影响 mock 展示数据，但不应影响主流程

## B. High Priority：P0 冻结前必须解决的问题

### B-01 首页文案与入口行为需要统一

- 页面：Home / Sidebar
- 问题描述：首页副标题仍为 `AI 自动验证平台`，人工验收希望改为 `Auto ML 自动验证平台`；点击 `AutoML Lab` 和 `开启新实验` 应都回到 `Start a new experiment` 首页并开始干净新流程。
- 用户影响：入口语义不一致，新实验按钮的行为不够明确。
- 当前实现情况：`HomePage.tsx` 副标题为 `AI 自动验证平台`；两个 sidebar 按钮都只 `navigate("home")`。
- 建议修改方式：更新首页副标题；结合 A-01 将两个入口统一为 reset + home。
- 涉及文件：`frontend/src/pages/HomePage.tsx`、`frontend/src/components/ChatSidebar.tsx`
- 验收标准：首页 H1 为 `Start a new experiment`，副标题为 `Auto ML 自动验证平台`；两个 sidebar 入口行为一致。
- 建议阶段：P0.5 Batch 1，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-02 只有 Feature Table AutoML 卡片应进入 Setup

- 页面：Home / Sidebar Dataset Library
- 问题描述：PRD 要求只有 Feature Table AutoML 卡片进入 Setup；当前 `Dataset Library` 占位点击也跳到 `feature`，容易误导成真实仓库或第二个 Setup 入口。
- 用户影响：用户可能从仓库入口进入新建实验，破坏 P0.5 对主流程入口的明确性。
- 当前实现情况：`ChatSidebar.tsx` 中 `数据集仓库` 按钮 `navigate("feature")`，同时标注 P0 占位。
- 建议修改方式：Dataset Library 在 P0.5 保持占位，不进入 Setup；可点击后显示占位页或 toast，说明真实仓库 P1/P2 Later。Feature Table 卡片是唯一 Setup 入口。
- 涉及文件：`frontend/src/components/ChatSidebar.tsx`，可选新增占位页组件
- 验收标准：点击 Home 的 `Feature Table AutoML` 进入 Setup；点击 `Time Series AutoML` 进入占位页；点击 `Dataset Library` 不进入 Setup，并明确显示 P0 占位。
- 建议阶段：P0.5 Batch 1，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-03 Setup 缺少原始前 5 行数据预览

- 页面：Setup / Dataset Preview
- 问题描述：PRD 要求上传后显示 Dataset Summary 和前若干行预览；当前只展示 metric cards 和列 summary 表，未渲染 `dataset.preview` 原始行。
- 用户影响：用户无法确认上传数据内容是否符合预期，尤其 target、group、特征列含义不可见。
- 当前实现情况：`routes_dataset.py` 返回 `preview` 两行 mock 数据；`FeatureExperimentPage.tsx` 的 `DatasetPreview` 只渲染 `column_summaries`，且最多 8 列。
- 建议修改方式：在 Dataset 区域新增 `Raw Preview` 表格或弹窗，P0.5 使用后端已有 mock `preview`，显示前 5 行。人工验收希望“预览原始数据”按钮弹窗，可按此实现。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`、`frontend/src/types/p0.ts`、可选样式 `frontend/src/styles.css`
- 验收标准：上传 demo CSV 后能看到/打开前 5 行原始数据预览；字段名与 mock preview 一致；弹窗可关闭。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否，除非要把 mock preview 扩为 5 行
- 是否会影响现有 mock 流程：否

### B-04 Setup 列信息预览缺少搜索与完整滚动体验

- 页面：Setup / Dataset Preview / Feature Selection
- 问题描述：重点检查要求列名、数据类型、缺失率、唯一值数量、列搜索；当前列 summary 有这些字段，但无搜索，仅 `slice(0, 8)` 展示，人工验收也要求可预览所有列并增加滚动。
- 用户影响：列多时无法查找目标列、特征列或 group 列，Setup 可用性不足。
- 当前实现情况：`DatasetPreview` 固定展示 `columns.slice(0, 8)`；`ColumnSelector` 固定展示 `slice(0, 18)`，无搜索。
- 建议修改方式：列 summary 表改为可滚动全量展示；增加列搜索框；Feature 多选同样支持搜索过滤。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`、`frontend/src/styles.css`
- 验收标准：上传后 Dataset Preview 能滚动查看所有列；搜索列名可过滤；Feature 手动选择区也可搜索。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-05 Target 必填态和单选下拉需更明确

- 页面：Setup / Problem Setup
- 问题描述：Target 已是单选下拉，但上传后自动选中；人工验收希望初始为“请选择”，必填项用星号标记，未满足时按钮置灰而不是提交后报错。
- 用户影响：用户不清楚哪些字段必填，容易误提交；自动默认也可能掩盖用户未确认 target。
- 当前实现情况：上传后 `setTargetColumn(summary.target_candidates[0] || "")`；Generate Plan 在无 dataset/target 时仍显示可点但 submit 后报错。
- 建议修改方式：保留候选推荐但要求用户确认，或显示推荐标签；必填项加 `*`；按钮 disabled 条件包含 dataset、target、必要 feature 设置。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`
- 验收标准：进入 Setup 初始必填项显示 `请选择`；未上传/未选 target 时 Generate Plan 灰色不可点；Target 下拉保持单选。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：只影响表单校验入口

### B-06 Features 控件不符合“全部特征 + 可搜索多选”期望

- 页面：Setup / Features
- 问题描述：当前使用 segmented button 切换“全部特征/多选特征”，人工验收希望改成下拉形式，包含“全部特征”和所有列复选，支持搜索。
- 用户影响：特征选择体验与验收期望不一致；列多时无法高效选择。
- 当前实现情况：`featureMode` 为 `all_except_target` 或 `manual`；手动选择是 chip checkbox 列表，无搜索。
- 建议修改方式：P0.5 可做一个 feature multi-select 下拉：顶部为“全部特征”复选/选项，下方为搜索和列复选；target 不可选，group 默认不作为 feature。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`、`frontend/src/styles.css`
- 验收标准：Features 控件可选择全部特征；可搜索列名并多选；target 不会出现在 feature 可选项；选择结果写入 draft。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-07 Subject / Group 缺少用途说明

- 页面：Setup / Subject / Group
- 问题描述：PRD 要求 group 为可选单选，并说明用于 LOSO / Group K-Fold、防止同主体泄漏；当前是单选下拉，但说明不足。
- 用户影响：算法工程师能理解字段，但新用户不清楚为什么建议选择 subject/group。
- 当前实现情况：`FeatureExperimentPage.tsx` 只有 label 和下拉选项，缺少用途提示。
- 建议修改方式：在控件下方增加短说明；保留空值选项；下拉仍排除 target。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`
- 验收标准：Subject / Group 下拉支持空值；每次只能选一列；控件旁或下方显示用途说明。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-08 YAML Preview 已有数据但未显示

- 页面：Agent Plan
- 问题描述：PRD 要求可查看 YAML；后端已经返回 `yaml_preview`，项目中也存在 `YamlPreview.tsx`，但 `AgentPlanPage.tsx` 没有渲染。
- 用户影响：用户无法审查计划配置，降低可解释性；当前实现与已有 API 数据不一致。
- 当前实现情况：`PlannerPreview` 类型包含 `yaml_preview`；`routes_planner.py` 返回 YAML 字符串；Agent Plan 页面未使用。
- 建议修改方式：在 Agent Plan 底部或 Planner Details 中接入 `YamlPreview` 折叠区。P0.5 应显示 mock YAML，并明确 `phase: P0`。
- 涉及文件：`frontend/src/pages/AgentPlanPage.tsx`、`frontend/src/components/YamlPreview.tsx`
- 验收标准：生成 plan 后可点击查看 YAML；内容包含 experiment_name、dataset_id、target、group、budget、selection_mode；默认可折叠。
- 建议阶段：P0.5 Batch 2，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### B-09 Results 顶部摘要不足，未显示 Top 模型列表

- 页面：Results / Overview / Leaderboard
- 问题描述：人工验收希望页面上方显示 Top5 模型，不足 5 个则显示全部；重点检查也要求 Results 显示 Top 模型、主要指标、实验信息。当前上方只突出 Best Model，Leaderboard 只在 tab 中显示。
- 用户影响：结果页第一屏信息不足，无法快速判断整体模型表现。
- 当前实现情况：`ExperimentResultPage.tsx` 的 hero 只显示 `result.best_model` 和 Task/Metric/Dataset/Validation；排行榜在 Leaderboard tab 中。
- 建议修改方式：Overview hero 增加 Top Models 区块，使用 `result.ranking.slice(0, 5)`；显示主指标、std、deployment 状态；实验信息包含 experiment name、task、target、features/group、budget。
- 涉及文件：`frontend/src/pages/ExperimentResultPage.tsx`、`frontend/src/styles.css`
- 验收标准：进入 Results 第一屏可看到 Top 模型列表；若 mock 只有 3 个则显示 3 个；显示 primary metric 和实验基本信息。
- 建议阶段：P0.5 Batch 3，P0 Freeze 前必须完成
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

## C. Medium Priority：提升体验但不阻止进入 P1

### C-01 Setup 页面整体文案、控件风格和信息层级需要收敛

- 页面：Setup
- 问题描述：人工验收认为 Setup 字体、控件风格、布局配色不够像专业软件；中文文案也存在不统一、过长问题。
- 用户影响：专业感不足，但不阻断主流程。
- 当前实现情况：`FeatureExperimentPage.tsx` 中中英文混排；部分文案为长句；CSS 使用较多卡片和高亮。
- 建议修改方式：统一中文优先，保留 `CSV`、`Agent`、`Random Forest` 等固定术语；标题改为“实验定义”；减少大段解释，提升信息密度。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`、`frontend/src/styles.css`
- 验收标准：Setup 主要控件中文命名一致；视觉更简洁；不改变 API payload。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### C-02 Sidebar 宽度、状态标签和折叠列表体验需要优化

- 页面：Sidebar
- 问题描述：人工验收指出 sidebar 有点窄；最近实验缺少“草稿/运行中/已完成”状态文字；运行中和已完成实验希望默认缩略，可展开，右侧有滚动轴。
- 用户影响：历史实验区域可读性弱，但 P0 目前仍是 hardcoded mock。
- 当前实现情况：CSS 固定 `220px`；`ExperimentItem` 只有 kind/page，无 status 字段；列表始终展开。
- 建议修改方式：宽度可调至 248-260px；给 mock item 增加 status 文案；运行中/已完成组默认折叠，最近实验默认展开；保持 mock 占位属性。
- 涉及文件：`frontend/src/components/ChatSidebar.tsx`、`frontend/src/styles.css`
- 验收标准：sidebar 不拥挤；实验项显示状态；运行中/已完成可展开收起；滚动正常。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### C-03 Setup 上传后缺少文件路径/来源显示

- 页面：Setup / Dataset
- 问题描述：人工验收希望上传后显示数据路径。浏览器前端无法获取真实本地绝对路径，最多显示文件名或 `webkitRelativePath`。
- 用户影响：用户对当前使用的数据来源确认不足。
- 当前实现情况：`DatasetSummary` 包含 `filename` 和 `format`，页面未明确显示文件路径/来源行。
- 建议修改方式：P0.5 显示 `File: <filename>`、`Format`、`Mock dataset_id`；不要承诺显示本地绝对路径。若未来 Electron/桌面容器支持路径再扩展。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`
- 验收标准：上传后 Dataset 区域显示文件名、格式、dataset_id；文案避免“真实路径”误导。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### C-04 Advanced Options 默认折叠与人工验收期望不一致

- 页面：Setup / Advanced Options
- 问题描述：人工验收希望高级选项不折叠，且不是必选项；部署内存上限默认不限制，模型偏好默认 Agent 自动选择。
- 用户影响：高级选项可发现性不足，但不阻断流程。
- 当前实现情况：`advancedOpen` 初始为 `false`；`max_memory_kb` 默认 512；selection mode 默认 `agent_auto`。
- 建议修改方式：高级选项默认展开或使用更轻量的“高级设置”区；内存上限默认空值/不限制，只有启用部署约束时才填写。
- 涉及文件：`frontend/src/pages/FeatureExperimentPage.tsx`、`backend/app/schemas/p0.py`（如要同步默认值）
- 验收标准：进入 Setup 可直接看到高级选项；未启用部署约束时内存上限显示“不限制”；生成 draft 不因空内存失败。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：可选，若 schema 默认改为 `None` 则涉及
- 是否会影响现有 mock 流程：轻微，需确保 draft payload 合法

### C-05 Agent Plan 页面视觉过花，报告感和工程信息不足

- 页面：Agent Plan
- 问题描述：人工验收希望 Agent Plan 更简洁、类似报告模板；同时为算法工程师提供更多模型相关信息。
- 用户影响：当前页面可操作但不够可信、信息组织略散。
- 当前实现情况：`AgentPlanPage.tsx` 使用多卡片网格、模型卡片和 timeline；模型信息仅 reason/search/cost。
- 建议修改方式：改为报告型结构：Dataset Analysis、Task、Metric、Validation、Models、Warnings、YAML；模型区用更紧凑表格或列表，显示模型类型、适用原因、搜索规模、运行成本、是否部署友好。
- 涉及文件：`frontend/src/pages/AgentPlanPage.tsx`、`frontend/src/styles.css`
- 验收标准：页面减少装饰性卡片；模型信息更清晰；可一屏扫描主要 plan。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### C-06 Agent Plan 添加模型交互应改为可选列表

- 页面：Agent Plan / Model Selection
- 问题描述：点击“添加模型”会直接加入 `Gradient Boosting`，人工验收希望弹出/展开复选框，让用户勾选一个或多个模型。
- 用户影响：当前行为不可预期，容易误加模型。
- 当前实现情况：`addFallbackModel()` 直接向 models 数组追加 `Gradient Boosting`。
- 建议修改方式：将“添加模型”改成下拉/弹窗复选列表，显示可添加模型，确认后写入 local/confirmed plan。
- 涉及文件：`frontend/src/pages/AgentPlanPage.tsx`
- 验收标准：点击添加模型不会立即改变列表；用户勾选并确认后才添加；可多选。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

### C-07 Run 日志信息密度不足

- 页面：Run
- 问题描述：人工验收希望日志显示更多信息：当前模型、具体阶段、后续真实训练时更多细节。P0.5 仍为 mock，但可让日志与确认后的 plan 更一致。
- 用户影响：运行页可信度不足，但不阻断流程。
- 当前实现情况：`routes_experiment.py` 返回 2-3 行固定日志；前端 fallback 也固定。
- 建议修改方式：前端基于 confirmed plan 生成更丰富 mock 日志，如读取数据、生成 folds、依次评估模型、汇总 Top 模型；明确标注 P0 mock。
- 涉及文件：`frontend/src/pages/ExperimentRunPage.tsx`，可选 `backend/app/api/routes_experiment.py`
- 验收标准：日志至少覆盖 dataset、validation、models、metric、mock completed；与 Agent Plan 修改保持一致。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：可选
- 是否会影响现有 mock 流程：否

### C-08 Leaderboard 指标列过少

- 页面：Results / Leaderboard
- 问题描述：人工验收希望排行榜评价指标更多；当前只有 Primary Metric、Std、Size、Deploy。
- 用户影响：结果比较信息不足。
- 当前实现情况：`routes_results.py` ranking 仅含 `macro_f1`、`std`、`deployment_ok`；前端固定展示这些列。
- 建议修改方式：P0.5 可在前端 mock 补充 Accuracy/Balanced Accuracy/Fit Time 等展示字段，或后端 mock ranking 增加字段；不要做真实计算。
- 涉及文件：`frontend/src/pages/ExperimentResultPage.tsx`、可选 `backend/app/api/routes_results.py`、`backend/app/schemas/p0.py`
- 验收标准：Leaderboard 显示至少 3 个比较指标；字段标注为 mock 结果；不声称真实训练。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：可选
- 是否会影响现有 mock 流程：否

### C-09 页面刷新后的状态提示需要更友好

- 页面：全局 / Plan / Run / Results
- 问题描述：当前没有 Router 和持久化；刷新后回到 Home 或内存状态丢失。P0 手册已记录，但页面级提示不足。
- 用户影响：刷新后用户可能以为实验丢失。
- 当前实现情况：`workflowStore` 为模块内存变量；没有 localStorage 或 URL state。
- 建议修改方式：P0.5 不建议做完整持久化；在空状态页文案明确“P0 mock 状态仅保存在当前页面会话，刷新后请重新开始”。
- 涉及文件：`frontend/src/pages/AgentPlanPage.tsx`、`frontend/src/pages/ExperimentRunPage.tsx`、`frontend/src/pages/ExperimentResultPage.tsx`
- 验收标准：刷新后页面不报错；空状态文案能解释原因并引导回首页/Setup。
- 建议阶段：P0.5 Batch 3
- 是否涉及后端：否
- 是否会影响现有 mock 流程：否

## D. P1/P2 Later：不应在 P0.5 实现

### D-01 真实数据解析与真实 DatasetAnalyzer

- 页面：Setup / Backend datasets
- 问题描述：CSV/Excel/MAT 真实解析、真实前 20 行、真实列统计属于 P1。
- 用户影响：P0.5 仍使用 mock preview，不能据此判断真实数据质量。
- 当前实现情况：`routes_dataset.py` 接收 `UploadFile` 但不读取内容，返回固定 mock summary。
- 建议修改方式：P0.5 只改善 mock preview 的呈现；真实 parser、DatasetAnalyzer、数据质量统计放入 P1。
- 涉及文件：未来 `backend/app/dataset/*`、`backend/app/api/routes_dataset.py`
- 验收标准：P0.5 文案明确 mock；P1 再验收真实文件解析。
- 建议阶段：P1
- 是否涉及后端：是
- 是否会影响现有 mock 流程：P1 实现时需保留 demo/mock 回退

### D-02 真实 RuleBasedPlanner / PlanValidator / PlanCompiler

- 页面：Agent Plan / Backend planner
- 问题描述：真实任务判断、metric 推荐、validation 推荐、模型过滤、YAML 落盘和 validator 属于 P1。
- 用户影响：P0.5 不能承诺真实可执行计划。
- 当前实现情况：`routes_planner.py` 返回固定 mock plan，只部分引用 draft 字段生成 YAML preview。
- 建议修改方式：P0.5 仅保证用户修改的 mock plan 能传递到 Run/Results；真实 planner pipeline 放入 P1。
- 涉及文件：未来 `backend/app/planner/*`、`backend/app/api/routes_planner.py`
- 验收标准：P0.5 页面不把 mock plan 说成真实分析；P1 另立验收。
- 建议阶段：P1
- 是否涉及后端：是
- 是否会影响现有 mock 流程：P1 需设计 mock/真实切换或兼容 demo

### D-03 真实 AutoML Engine、训练、split 和指标计算

- 页面：Run / Results / Backend experiments
- 问题描述：真实 K-Fold、Stratified K-Fold、Group K-Fold、LOSO、Grid Search、模型训练和指标计算属于 P1。
- 用户影响：P0.5 Run/Results 只能展示 mock 过程和 mock 排行。
- 当前实现情况：`routes_experiment.py` 固定返回 running/completed；`routes_results.py` 固定 ranking。
- 建议修改方式：P0.5 不实现真实训练；只让 mock 结果与用户确认的 plan 一致。
- 涉及文件：未来 `backend/app/automl/*`、`backend/app/api/routes_experiment.py`、`backend/app/api/routes_results.py`
- 验收标准：P0.5 文案不误导；P1 再验收真实训练。
- 建议阶段：P1
- 是否涉及后端：是
- 是否会影响现有 mock 流程：P1 需保留稳定的测试数据或 mock 模式

### D-04 真实 HTML 报告、最终模型保存、Python 工程导出

- 页面：Results / Report / Model Details / Export
- 问题描述：HTML 报告属于 P2 结果交付能力；最终模型保存、Python 工程导出也不应进入 P0.5。
- 用户影响：P0.5 Report / Model Details / Predictions 仍为占位。
- 当前实现情况：Results 对这些 tab 显示“后续版本展开”；保存最终模型按钮 disabled。
- 建议修改方式：P0.5 保持占位并优化说明；不要接入真实报告或导出。
- 涉及文件：未来 `backend/app/reports/*`、`backend/app/exports/*`、`frontend/src/pages/ExperimentResultPage.tsx`
- 验收标准：P0.5 占位清晰，不误导用户可导出真实报告。
- 建议阶段：P2
- 是否涉及后端：是
- 是否会影响现有 mock 流程：否

### D-05 Dataset Library 真实仓库

- 页面：Sidebar / Dataset Library
- 问题描述：数据集仓库后端、历史数据集管理、搜索、复用属于 P1/P2 Later，不应 P0.5 实现。
- 用户影响：P0.5 只能作为占位，不应进入 Setup。
- 当前实现情况：Dataset Library 按钮跳转 Setup，容易误导。
- 建议修改方式：P0.5 改为占位页或轻提示；真实仓库后端放入 Later。
- 涉及文件：未来 dataset library 前后端模块
- 验收标准：P0.5 不出现真实仓库承诺；入口不破坏主流程。
- 建议阶段：P1/P2 Later
- 是否涉及后端：未来涉及
- 是否会影响现有 mock 流程：否

### D-06 LLM Provider 接入与 Settings 持久化

- 页面：Settings / Agent Planner
- 问题描述：OpenAI-compatible、Anthropic、Ollama 真实连接、fallback 和设置持久化属于 P3 或后续，不应纳入 P0.5。
- 用户影响：P0.5 Settings 仍为 mock，占位即可。
- 当前实现情况：`routes_settings.py` 返回默认设置；test connection 明确 provider 未被联系。
- 建议修改方式：P0.5 只优化文案，避免用户误以为已接入真实 provider。
- 涉及文件：未来 `backend/app/llm/*`、`backend/app/settings/*`
- 验收标准：Settings 页面清楚标注 P0 mock，不影响主流程。
- 建议阶段：P3
- 是否涉及后端：未来涉及
- 是否会影响现有 mock 流程：否

### P1-001 Experiment Draft Save Confirmation

- 来源：P0验收记录补充需求
- 页面：Sidebar / Home / 全局 Workflow
- 问题描述：当用户点击“开启新实验”时，如果当前存在未完成实验，需要提示用户“当前实验尚未完成，是否保存为草稿？”，并提供三个选项：保存草稿并开始新实验、放弃当前实验并开始新实验、取消。
- 用户影响：如果没有确认机制，用户可能误操作开启新实验，导致当前实验配置丢失。
- 当前实现情况：P0.5 当前不实现真实草稿保存；Workflow Reset 可直接清空当前实验状态并开始新实验。
- 建议修改方式：放入 P1，结合 Experiment Draft Storage、Experiment History、Draft Recovery 统一设计。P0.5 不实现该确认弹窗，避免引入半成品草稿能力。
- 涉及文件：未来 `frontend/src/components/ChatSidebar.tsx`、`frontend/src/stores/workflowStore.ts`、未来 draft/history 前后端模块
- 验收标准：当存在未完成实验时，点击“开启新实验”弹出确认对话框；选择“保存草稿并开始新实验”会保存当前配置并 reset；选择“放弃当前实验并开始新实验”会直接 reset；选择“取消”保持当前页面和 workflow state 不变。
- 建议阶段：P1
- 优先级：P1
- 当前状态：Backlog
- 涉及未来能力：Experiment Draft Storage、Experiment History、Draft Recovery
- 是否涉及后端：是，P1 实现草稿存储和历史恢复时涉及
- 是否会影响现有 mock 流程：P0.5 不影响；P1 实现时需要兼容当前 reset/new experiment 流程

## P0.5 推荐修改顺序

### Batch 1：流程状态和入口一致性

范围：

- A-01 新建实验 reset workflow state。
- A-02 运行中/已完成状态锁定 Setup 和 Agent Plan。
- A-03 Agent Plan 确认修改写回并传递到 Run/Results。
- B-01 首页文案和 sidebar 两个首页入口行为一致。
- B-02 Dataset Library 改成占位，不再进入 Setup。

验收标准：

- 从任意阶段点击 `AutoML Lab` 或 `开启新实验` 都回到干净首页。
- 只有 Home 的 `Feature Table AutoML` 进入 Setup。
- 运行后返回 Setup/Agent Plan 不可误改。
- 修改 Agent Plan 后，Run/Results 展示与用户确认内容一致。

### Batch 2：Setup 数据理解和计划可解释性

范围：

- B-03 原始前 5 行预览。
- B-04 列 summary 全量滚动和列搜索。
- B-05 Target 必填态和单选下拉确认。
- B-06 Features 改为“全部特征 + 可搜索多选”。
- B-07 Subject / Group 用途说明。
- B-08 YAML Preview 显示。

验收标准：

- 上传后显示 Dataset Summary、原始数据预览、列名、类型、缺失率、唯一值数量。
- Target 为单选下拉，必填态明确。
- Features 支持全部特征和可搜索多选。
- Subject / Group 可选单选，并说明 LOSO / Group K-Fold 用途。
- Agent Plan 可查看 YAML。

### Batch 3：视觉 polish 和信息密度

范围：

- B-09 Results 顶部 Top 模型和实验信息。
- C-01 Setup 文案和视觉层级。
- C-02 Sidebar 宽度、状态标签、折叠列表。
- C-03 文件来源显示。
- C-04 Advanced Options 默认和内存上限语义。
- C-05 Agent Plan 报告化。
- C-06 添加模型交互。
- C-07 Run mock 日志增强。
- C-08 Leaderboard 更多 mock 指标。
- C-09 刷新后空状态提示。

验收标准：

- 页面整体更简洁、专业、信息密度更合理。
- Results 第一屏能看到 Top 模型、主指标、实验信息。
- Run 日志和 Leaderboard 信息更完整，但仍明确 P0 mock。
- 刷新/空状态不报错，能引导用户重新开始。

## P0 Freeze 前必须完成的问题

必须完成：

- A-01 新建实验不清空旧 workflow state。
- A-02 已运行/已完成状态下仍可修改 Setup / Agent Plan。
- A-03 Agent Plan 修改未传递到 Run / Results。
- B-01 首页文案与入口行为统一。
- B-02 只有 Feature Table AutoML 卡片进入 Setup。
- B-03 Setup 原始前 5 行数据预览。
- B-04 列 summary 搜索与全量滚动。
- B-05 Target 必填态和单选下拉确认。
- B-06 Features 全部特征和可搜索多选。
- B-07 Subject / Group 用途说明。
- B-08 YAML Preview 显示。
- B-09 Results 顶部 Top 模型、主要指标、实验信息。

可在 Freeze 后但 P1 前继续优化：

- C-01 到 C-09 的视觉、文案、信息密度和占位提示优化。

## 当前是否建议立即开始 P1

不建议立即开始 P1。

理由：

- 当前 P0 主流程仍存在状态污染和 Agent Plan 修改不生效两个核心体验问题。
- Setup 数据理解能力在 UI 层还不够完整，用户上传后缺少原始数据预览、搜索和高效特征选择。
- Results 第一屏还不能充分反映用户确认的实验计划。

建议先完成 P0.5 Batch 1 和 Batch 2，并至少完成 Batch 3 中的 Results 顶部摘要与 Run/Leaderboard 信息密度优化，再进入 P1。这样 P1 的真实 DatasetAnalyzer、RuleBasedPlanner 和 AutoML Engine 接入时，前端流程和状态语义会更稳定。
