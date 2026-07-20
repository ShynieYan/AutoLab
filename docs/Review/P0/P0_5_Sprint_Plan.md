# P0.5 Sprint Plan

本文用于建立 P0.5 的 Issue -> Backlog -> Sprint -> 修改 -> 验收关闭流程。

输入来源：

- `docs/Review/p0验收记录.xlsx`
- `docs/Review/P0/P0_5_Improvement_Backlog.md`
- `docs/Review/P0/P0_5_Implementation_Plan.md`

说明：用户请求中的 `docs/Review/P0/P0_验收记录.xlsx` 当前未在工作区中找到；实际读取到的验收表为 `docs/Review/p0验收记录.xlsx`。

## 1. P0 验收 Issue 编号

| Issue ID | 页面 | 问题描述 | 优先级 | 来源（验收记录编号） | 当前状态 |
| --- | --- | --- | --- | --- | --- |
| P0-001 | 全局 / Setup | 实验设置部分的字体、控件风格、布局配色需要优化，开始新实验配置部分应更简约高级，目前不像专业软件。 | Medium | 1 | Open |
| P0-002 | 全局 / Sidebar / Setup / Agent Plan | 若当前实验正在运行或已完成，从侧边栏点击选择该实验时，Setup 和 Agent Plan 不允许修改；草稿阶段允许修改。 | Blocker | 2 | Open |
| P0-003 | Home | 首页 `AI 自动验证平台` 希望改为 `Auto ML 自动验证平台`。 | High | 3 | Open |
| P0-004 | Sidebar | 左侧边栏偏窄，建议稍微加宽。 | Medium | 4 | Open |
| P0-005 | Sidebar | 最近实验应显示状态：草稿、已完成、运行中。 | Medium | 5 | Open |
| P0-006 | Sidebar | 运行中实验和已完成实验希望默认缩略，点击展开，右侧增加滚动轴。 | Medium | 6 | Open |
| P0-007 | Sidebar / New Experiment | 在 Setup、Agent Plan、Run、Result 阶段点击开始新实验，没有提示是否将当前实验配置作为草稿。 | Blocker | 7 | Open |
| P0-008 | Setup | 所有控件优先使用中文表述，`Agent`、`CSV`、`Random Forest` 等固定搭配可保留英文。 | Medium | 8 | Open |
| P0-009 | Setup | 中文表述尽量简洁、标准。 | Medium | 9 | Open |
| P0-010 | Setup / Dataset | 上传数据集后希望有一行显示数据路径或数据来源。 | Medium | 10 | Open |
| P0-011 | Setup / Dataset Preview | Dataset Preview 希望增加预览原始数据按钮，点击后弹出原始表格数据，右上角可关闭。 | High | 11 | Open |
| P0-012 | Setup / Dataset Preview | Dataset Preview 希望可以预览所有列类型，在当前基础上增加滚动。 | High | 12 | Open |
| P0-013 | Setup / Required Fields | 实验配置参数需要星号标记必填；初始状态为请选择；必填未设置时 Generate Plan 等按钮灰色不可点；高级选项不折叠且非必填；部署内存默认不限制；模型偏好默认 Agent 自动选择。 | High | 13 | Open |
| P0-014 | Setup / Experiment Definition / Features | `定义建模问题` 改为 `实验定义`；Experiment Name 默认为文件名加日期且可修改；特征选择改为下拉多选，包含全部特征和可勾选特征。 | High | 14 | Open |
| P0-015 | Agent Plan | Agent Plan 页面希望更简洁，类似报告模板，目前太花哨。 | Medium | 15 | Open |
| P0-016 | Agent Plan / Model Selection | 候选模型点击添加模型后不应直接加入，应提供复选框让用户选择一个或多个模型。 | Medium | 16 | Open |
| P0-017 | Agent Plan | Agent Plan 应提供更多信息，面向算法工程师展示更多模型和计划相关信息。 | Medium | 17 | Open |
| P0-018 | Run | Run 页面太简单，希望日志显示更多信息，包括当前模型、具体阶段等。 | High | 18 | Open |
| P0-019 | Results | Results 页面上方只显示 BestModel，希望显示 Top5 模型，不足 5 个则显示全部。 | High | 19 | Open |
| P0-020 | Results / Leaderboard | Leaderboard 模型排行榜希望显示更多评价指标。 | Medium | 20 | Open |

## 2. Sprint 规划

Sprint 按用户问题闭环组织，而不是按页面模块简单拆分。

### Sprint 1.1：Workflow Foundation

目标：

建立稳定、可重复的实验生命周期，解决“运行后能否修改”“重新开始是否污染旧状态”的基础问题。

解决 Issue：

- P0-002
- P0-007

涉及页面：

- Sidebar
- Home
- Setup
- Agent Plan
- Run
- Results

涉及文件：

- `frontend/src/stores/workflowStore.ts`
- `frontend/src/stores/useWorkflow.ts`
- `frontend/src/types/p0.ts`
- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/components/StepPills.tsx`
- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/pages/ExperimentRunPage.tsx`
- `frontend/src/pages/ExperimentResultPage.tsx`

验收标准：

- 用户可以完整执行 `Home -> Setup -> Agent Plan -> Run -> Results`。
- Run 开始后，Setup 和 Agent Plan 只能查看，不能修改。
- Results 页面返回 Setup / Agent Plan 时仍然只读。
- 点击 `AutoML Lab` 或 `开启新实验` 后回到 `Start a new experiment`。
- 重新开始实验时，不继承旧 dataset、draft、plan、run、result。
- 如 P0.5 不实现真实草稿保存，必须至少保证不会误保留旧状态。

### Sprint 1.2：Home 与入口一致性

目标：

统一首页和新实验入口语义，避免用户从错误入口进入 Setup。

解决 Issue：

- P0-003

补充 Backlog 任务：

- Dataset Library 改为占位，不进入 Setup。
- 只有 Feature Table AutoML 卡片进入 Setup。

涉及页面：

- Home
- Sidebar
- Dataset Library 占位入口

涉及文件：

- `frontend/src/pages/HomePage.tsx`
- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/app/App.tsx`
- 可选：新增 Dataset Library 占位页

验收标准：

- 首页副标题显示为 `Auto ML 自动验证平台`。
- `AutoML Lab` 和 `开启新实验` 都回到 `Start a new experiment`。
- `Feature Table AutoML` 是唯一进入 Setup 的首页业务入口。
- `Dataset Library` 不进入 Setup，并明确是 P0 占位。
- `Time Series AutoML` 仍进入占位页。

### Sprint 2.1：Setup 输入约束与必填闭环

目标：

先解决 Setup 是否能正确、可靠地完成实验输入的问题，不处理视觉 polish。

解决 Issue：

- P0-013
- P0-014

涉及页面：

- Setup

涉及文件：

- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/types/p0.ts`
- `frontend/src/stores/workflowStore.ts`
- 可选：`frontend/src/styles.css`，仅限必要布局支持，不做视觉优化

验收标准：

- 必填项有明确标记。
- 初始状态为“请选择”。
- Dataset / Target 等必填项未满足时，Generate Plan 按钮不可点击。
- `定义建模问题` 改为 `实验定义`。
- Experiment Name 默认为文件名加日期，且用户可修改。
- Features 支持全部特征和可勾选多选。
- 选择结果能进入 draft，并被后续 Agent Plan 使用。

### Sprint 2.2：Dataset Understanding

目标：

解决用户上传数据后能否理解数据集的问题。

解决 Issue：

- P0-010
- P0-011
- P0-012

涉及页面：

- Setup
- Dataset Preview

涉及文件：

- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/types/p0.ts`
- 可选：`backend/app/api/routes_dataset.py`，仅在需要补足 mock preview 行数时使用
- 可选：`frontend/src/styles.css`，仅限弹窗和滚动容器必要样式

验收标准：

- 上传后显示文件名、格式、dataset_id 或数据来源说明。
- 不承诺浏览器无法获取的真实本地绝对路径。
- Dataset Preview 有“预览原始数据”入口。
- 点击后能查看原始表格数据，并可关闭。
- 列信息表可滚动查看所有列。
- 列信息至少包含列名、类型、缺失率、唯一值数量。

### Sprint 2.3：DatasetAnalyzer Backend

目标：

使用真实上传数据生成 `DatasetSummary`，建立最终 AutoML 架构中的 `Dataset -> DatasetAnalyzer -> Planner -> AutoML Engine` 数据理解基础。

解决 Issue：

- Backlog-only：真实 DatasetAnalyzer 后端能力

涉及页面：

- Setup
- Dataset Preview

涉及文件：

- `backend/app/dataset/loader.py`
- `backend/app/dataset/analyzer.py`
- `backend/app/api/routes_dataset.py`
- 可选：`backend/app/schemas/p0.py`
- 可选：`frontend/src/types/p0.ts`，仅在 DatasetSummary 字段需要对齐时修改

实现范围：

- CSV 读取。
- XLSX 读取。
- rows。
- columns。
- preview。
- column summaries。
- missing rate。
- unique count。
- target candidates。
- group candidates。

禁止：

- Agent。
- Planner。
- LLM。
- AutoML 训练。
- Metric 自动推荐。
- Validation 自动推荐。
- YAML 生成。

验收标准：

- 上传 CSV 后，DatasetSummary 来自真实文件内容，而不是固定 mock。
- 上传 XLSX 后，DatasetSummary 来自真实文件内容，而不是固定 mock。
- `rows` 与真实数据行数一致。
- `columns` 与真实数据列数一致。
- `preview` 返回真实数据前 N 行，字段名与真实列名一致。
- `column_summaries` 包含每列 `name`、`dtype`、`missing_ratio`、`unique_count`。
- `target_candidates` 基于列名 / 数据特征给出候选目标列，但不触发 Planner。
- `group_candidates` 能识别 `subject_id`、`patient_id`、`user_id` 等疑似 group 列。
- `routes_dataset.py` 通过 DatasetAnalyzer 生成响应，不再直接拼固定 mock summary。
- 不调用 Agent / Planner / LLM / AutoML Engine。
- 保留 P0 demo 可用性：真实解析失败时应返回清晰错误，不影响重新上传。

后续 Planner 依赖关系：

- Sprint3.1 Agent Plan 不应再依赖固定 mock DatasetSummary。
- Planner 输入应使用 Sprint2.3 生成的真实 `DatasetSummary` / `ExperimentDraft`。
- RuleBasedPlanner 后续可基于真实列类型、缺失率、唯一值数量、target/group candidates 决定 task、metric、validation、models。
- AutoML Engine 后续使用 DatasetAnalyzer 输出的数据集元信息和用户确认配置作为训练前置条件。

### Sprint 2.4：Setup 文案与基础可用性

目标：

处理 Setup 文案一致性和基本可读性，不进入全局 UI Polish。

解决 Issue：

- P0-008
- P0-009

涉及页面：

- Setup

涉及文件：

- `frontend/src/pages/FeatureExperimentPage.tsx`

验收标准：

- Setup 控件优先使用中文表达。
- `Agent`、`CSV`、`Random Forest` 等固定术语保留英文。
- 中文文案简洁、标准。
- 不改变功能范围，不引入真实数据解析。

### Sprint 3.1：Agent Plan 信息确认闭环

目标：

让 Agent Plan 成为可审阅的实验计划确认页，并确保模型选择行为可控。

解决 Issue：

- P0-015
- P0-016
- P0-017

补充 Backlog 任务：

- YAML Preview 显示。
- Planner Summary 显示。

涉及页面：

- Agent Plan

涉及文件：

- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/components/YamlPreview.tsx`
- `frontend/src/types/p0.ts`
- 可选：`frontend/src/styles.css`

验收标准：

- Agent Plan 页面结构更接近报告式确认页。
- 用户能清晰看到 Dataset、Task、Metric、Validation、Models、Warnings、Planner 信息。
- 添加模型时不会直接加入固定模型，必须由用户勾选确认。
- 删除和添加模型会影响最终 confirmed plan。
- YAML Preview 可查看，且标明 P0 mock。

### Sprint 4.1：Run 可观察性

目标：

解决用户在运行过程中看不到当前模型和各模型状态的问题。

解决 Issue：

- P0-018

涉及页面：

- Run

涉及文件：

- `frontend/src/pages/ExperimentRunPage.tsx`
- `frontend/src/stores/workflowStore.ts`
- `frontend/src/types/p0.ts`
- 可选：`backend/app/api/routes_experiment.py`

验收标准：

- Run 页面能显示当前正在运行的模型。
- Run 页面能显示 Agent Plan 中所有 confirmed models 的运行状态。
- 日志能显示当前阶段、当前模型和 mock 运行状态。
- 若用户在 Agent Plan 删除某模型，Run 页面不应继续显示该模型。
- Run 展示仍明确属于 P0 mock，不实现真实训练。

### Sprint 4.2：Results 摘要与模型排名

目标：

解决结果页第一屏信息不足，以及排行榜指标不足的问题。

解决 Issue：

- P0-019
- P0-020

涉及页面：

- Results
- Leaderboard

涉及文件：

- `frontend/src/pages/ExperimentResultPage.tsx`
- `frontend/src/stores/workflowStore.ts`
- `frontend/src/types/p0.ts`
- 可选：`backend/app/api/routes_results.py`
- 可选：`backend/app/schemas/p0.py`

验收标准：

- Results 顶部显示 Top5 模型；不足 5 个则显示全部。
- Results 显示实验基本信息、主指标、验证策略。
- Leaderboard 显示更多评价指标，至少包含主指标、标准差、部署状态，并可补充 mock 指标。
- Results 与 Agent Plan confirmed plan 一致，不显示已删除模型。
- 不实现真实训练指标计算。

### Sprint 5.1：Sidebar 可读性与状态展示

目标：

解决 Sidebar 信息组织和实验状态可读性问题。

解决 Issue：

- P0-004
- P0-005
- P0-006

涉及页面：

- Sidebar

涉及文件：

- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/styles.css`

验收标准：

- Sidebar 宽度更合理。
- 最近实验显示草稿、运行中、已完成状态。
- 运行中实验和已完成实验默认缩略。
- 用户点击后可展开。
- 列表区域滚动正常。

### Sprint 5.2：全局 UI Polish

目标：

最后统一整体专业感，处理字体、配色、控件风格、间距等体验问题。

解决 Issue：

- P0-001

涉及页面：

- 全局
- Home
- Setup
- Agent Plan
- Run
- Results
- Sidebar

涉及文件：

- `frontend/src/styles.css`
- `frontend/src/components/*`
- `frontend/src/pages/*`

验收标准：

- 整体更简约、专业。
- 控件风格统一。
- 字体层级稳定。
- 配色和布局不再显得临时或不专业。
- 不改变业务逻辑，不引入真实训练或真实数据解析。

## 3. Implementation Plan 检查

### 3.1 没有直接对应验收 Issue 的任务

以下任务在 Backlog / Implementation Plan 中存在，但不直接来自验收记录 1-20。建议保留，但应标记为 Backlog 补充项，而不是验收表原始 Issue：

- Dataset Library 改为占位，不进入 Setup。
- 只有 Feature Table AutoML 卡片进入 Setup。
- Agent Plan 修改同步 Run / Results。
- Workflow Reset 清空 `confirmedPlan`。
- 建立统一生命周期 `Draft / Running / Finished`。
- YAML Preview 显示。
- Subject / Group 用途说明。
- 页面刷新后的空状态提示。
- Settings / LLM Provider 真实接入不进入 P0.5。
- RuleBasedPlanner / AutoML Engine 不进入 P0.5。
- 真实 DatasetAnalyzer 后端能力已调整进入 Sprint 2.3，作为 Planner 前置依赖。

建议处理方式：

- 将这些任务作为 Sprint 的“补充 Backlog 任务”。
- 若后续需要严格追踪，可新增 `P0-Bxx` 类型的 Backlog-only Issue，避免和验收记录 Issue 混淆。

### 3.2 没有 Sprint 的 Issue

当前 20 个验收 Issue 均已纳入 Sprint：

- P0-001 -> Sprint 5.2
- P0-002 -> Sprint 1.1
- P0-003 -> Sprint 1.2
- P0-004 -> Sprint 5.1
- P0-005 -> Sprint 5.1
- P0-006 -> Sprint 5.1
- P0-007 -> Sprint 1.1
- P0-008 -> Sprint 2.4
- P0-009 -> Sprint 2.4
- P0-010 -> Sprint 2.2
- P0-011 -> Sprint 2.2
- P0-012 -> Sprint 2.2
- P0-013 -> Sprint 2.1
- P0-014 -> Sprint 2.1
- P0-015 -> Sprint 3.1
- P0-016 -> Sprint 3.1
- P0-017 -> Sprint 3.1
- P0-018 -> Sprint 4.1
- P0-019 -> Sprint 4.2
- P0-020 -> Sprint 4.2

### 3.3 范围过大的 Sprint / Phase

原 Implementation Plan 中的 Phase 粒度过大，不适合作为直接开发 Sprint：

- Phase 1 Workflow 同时包含 reset、入口统一、运行锁、confirmed plan、Dataset Library，占用多个用户问题闭环。
- Phase 2 Dataset UX 同时包含 Raw Preview、Dataset Summary、列搜索、Target、Features、Subject/Group、YAML Preview，跨度过大。
- Phase 3 Agent Plan UX 同时包含报告化、模型选择、Planner Summary、信息密度优化，适合作为一个中型 Sprint，但需谨慎控制范围。
- Phase 4 Results UX 同时包含 Run Log、Results Summary、Top5、Leaderboard、Experiment Summary，建议拆成 Run 和 Results 两个 Sprint。
- Phase 5 UI Polish 太宽，建议拆成 Sidebar 状态展示和全局 polish 两个 Sprint。

建议：

- 保留原 Implementation Plan 作为阶段性路线图。
- 以本文 Sprint Plan 作为实际开发排期。
- 每个 Sprint 开始前明确“本 Sprint 不做什么”，避免再次扩大范围。

## 4. 推荐开发顺序

推荐顺序遵循：

1. 先解决阻断用户流程的问题。
2. 再解决状态一致性问题。
3. 再解决核心交互问题。
4. 之后处理 Dataset UX、Agent Plan、Results。
5. 最后做 UI Polish。

### 推荐顺序

1. Sprint 1.1：Workflow Foundation
   - 优先级最高。
   - 解决运行锁和重新开始状态污染。

2. Sprint 1.2：Home 与入口一致性
   - 统一新实验入口。
   - 避免 Dataset Library 误进入 Setup。

3. Sprint 2.1：Setup 输入约束与必填闭环
   - 先保证用户能正确提交实验配置。

4. Sprint 2.2：Dataset Understanding
   - 再提升用户对上传数据的理解。

5. Sprint 2.3：DatasetAnalyzer Backend
   - 使用真实数据生成 DatasetSummary。
   - 作为后续 Planner / AutoML Engine 的数据理解前置。

6. Sprint 2.4：Setup 文案与基础可用性
   - 清理 Setup 表述问题，为后续体验打底。

7. Sprint 3.1：Agent Plan 信息确认闭环
   - 优化计划确认和模型选择。

8. Sprint 4.1：Run 可观察性
   - 让用户看到当前模型和所有确认模型的运行状态。

9. Sprint 4.2：Results 摘要与模型排名
   - 完成结果页判断信息。

10. Sprint 5.1：Sidebar 可读性与状态展示
   - 优化侧边栏状态和列表。

11. Sprint 5.2：全局 UI Polish
    - 最后统一视觉和专业感。

### P0 Freeze 前建议必须完成

- Sprint 1.1
- Sprint 1.2
- Sprint 2.1
- Sprint 2.2
- Sprint 2.3
- Sprint 3.1 的 confirmed plan / 模型选择闭环部分
- Sprint 4.1
- Sprint 4.2

可延后但建议 P1 前完成：

- Sprint 2.4
- Sprint 5.1
- Sprint 5.2

## 5. 是否建议调整原 Implementation Plan

建议调整。

原因：

- 原 Implementation Plan 更像阶段路线图，不适合作为 Issue 关闭流程。
- Phase 粒度较大，容易在开发中扩大范围。
- 当前团队希望采用 Issue -> Sprint -> 修改 -> 验收关闭流程，因此需要 Sprint Plan 作为实际执行文件。

建议保留原 Implementation Plan，但将其定位为：

- 产品体验阶段路线图。
- P0.5 范围边界说明。
- Sprint Plan 的上层参考。

建议后续执行以本文为准：

- 每个 Sprint 只关闭明确 Issue。
- 未列入 Sprint 的 Backlog 任务不得顺手实现。
- 每个 Sprint 完成后更新 Issue 当前状态。
