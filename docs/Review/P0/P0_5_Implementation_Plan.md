# P0.5 Implementation Plan

本文基于 `docs/Review/P0/P0_5_Improvement_Backlog.md` 重新整理为开发执行计划。本文不替代 Backlog，也不改变 P0.5 的范围边界：P0.5 只完善 P0 mock 主流程的产品体验、状态一致性和页面可用性，不实现真实数据解析、真实训练、真实报告、真实 Dataset Library 或 LLM 接入。

P0.5 的核心目标是让用户在 mock 模式下完成一条可信、一致、可重新开始的实验流程：

```text
Home -> Setup -> Agent Plan -> Run -> Results -> New Experiment
```

## Phase 1：Workflow

目标：修复整个实验状态机，保证实验从创建、配置、确认、运行、结果到重新开始的状态一致。

### 开发范围

1. Workflow Reset
   - 为 workflow state 增加统一 reset 能力。
   - reset 范围包括 dataset、draft、plan、confirmed plan、run status、result。
   - reset 后不保留旧实验的任何 Setup / Agent Plan / Run / Results 状态。

2. Home / New Experiment 统一入口
   - 点击 `AutoML Lab` 回到 `Start a new experiment` 首页。
   - 点击 `开启新实验` 回到同一个首页。
   - 两个入口行为一致：均执行 workflow reset。
   - 首页副标题统一为 `Auto ML 自动验证平台`。

3. 运行后锁定 Setup / Agent Plan
   - 草稿阶段允许修改 Setup 和 Agent Plan。
   - Run 已启动后，Setup 和 Agent Plan 进入只读/锁定态。
   - Results 阶段返回前序页面时只能查看，不允许误改。
   - 页面应显示当前实验状态，避免用户误以为修改会影响已完成结果。

4. Agent Plan 修改同步 Run / Results
   - Agent Plan 中 task、metric、validation、models 的修改必须形成 confirmed plan。
   - 点击“确认并开始实验”时，以 confirmed plan 作为后续 Run / Results 的展示依据。
   - Run 日志、当前模型、validation、metric、Results 摘要、Leaderboard 都应反映用户最终确认的计划。
   - P0.5 不要求后端真实执行，只要求 mock 展示一致。

5. Dataset Library 改为占位
   - Dataset Library 不再进入 Setup。
   - Dataset Library 保持 P0 占位状态。
   - 可显示占位页或提示：真实数据集仓库不在 P0.5 范围。
   - 只有 Home 的 `Feature Table AutoML` 卡片可以进入 Setup。

### 主要涉及文件

- `frontend/src/stores/workflowStore.ts`
- `frontend/src/stores/useWorkflow.ts`
- `frontend/src/app/App.tsx`
- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/components/StepPills.tsx`
- `frontend/src/pages/HomePage.tsx`
- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/pages/ExperimentRunPage.tsx`
- `frontend/src/pages/ExperimentResultPage.tsx`

后端原则：

- 优先前端完成 P0.5 状态一致性。
- 如需后端 mock API 接收 confirmed plan snapshot，可作为增强项，但不作为 Phase 1 必要条件。

### 验收标准

- 从任意阶段点击 `AutoML Lab` 或 `开启新实验`，都回到干净首页。
- 重新点击 `Feature Table AutoML` 进入 Setup 时，不残留旧 dataset、draft、plan、run、result。
- 已启动 Run 或已进入 Results 后，Setup / Agent Plan 不允许继续修改。
- 在 Agent Plan 删除模型、修改 metric、修改 validation 后，Run / Results 显示与修改后的计划一致。
- Dataset Library 不进入 Setup，并明确是 P0 占位。

### 完成判定

完成后可以完整重新开始一次实验，并保证实验状态一致。

## Phase 2：Dataset UX

目标：让用户上传数据后，可以完整理解数据集，并完成实验配置。

### 开发范围

1. Raw Preview
   - 上传后提供原始数据预览入口。
   - 支持弹窗或内嵌表格。
   - P0.5 使用现有 mock `dataset.preview` 数据。
   - 显示前 5 行；若 mock 数据不足 5 行，可扩展 mock preview 或显示已有行。
   - 弹窗需要可关闭。

2. Dataset Summary
   - 上传后展示文件名、格式、dataset_id、行数、列数。
   - 显示文件来源时避免承诺浏览器不可获得的本地绝对路径。
   - 可显示 `File`、`Format`、`Dataset ID`、`Rows`、`Columns`、`Max Missing` 等摘要。

3. 列搜索
   - Dataset Preview 支持按列名搜索。
   - 列 summary 表可滚动查看所有列。
   - 列 summary 至少包含：列名、数据类型、缺失率、唯一值数量。

4. Target 必填
   - Target 为单选下拉。
   - 初始态显示“请选择”。
   - 必填项以 `*` 标记。
   - 未上传数据或未选择 Target 时，Generate Plan 按钮置灰，不再依赖提交后报错。
   - 可保留推荐 target，但需要让用户明确确认。

5. Features 多选搜索
   - Features 支持“全部特征”。
   - Features 支持可搜索多选。
   - Target 不可作为 feature。
   - Subject / Group 默认不作为 feature，除非后续明确允许。
   - 选择结果必须写入 draft。

6. Subject / Group
   - Subject / Group 是可选单选下拉。
   - 下拉可选择空值，表示不使用 group。
   - 不允许选择 Target 作为 Subject / Group。
   - 控件附近说明其用途：用于 LOSO / Group K-Fold，降低同一 subject 数据泄漏风险。

7. YAML Preview
   - Agent Plan 页面显示已有 `yaml_preview`。
   - 默认折叠，可展开查看。
   - 内容应包含 experiment name、dataset id、target、group、budget、selection mode。
   - 明确标注 P0 mock YAML，不表示真实可执行训练配置。

### 主要涉及文件

- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/components/YamlPreview.tsx`
- `frontend/src/types/p0.ts`
- `frontend/src/styles.css`
- 可选：`backend/app/api/routes_dataset.py`，仅用于补足 mock preview 行数

### 验收标准

- 用户上传数据后，可以看到 Dataset Summary。
- 用户可以打开 Raw Preview 查看原始前 5 行。
- 用户可以查看并搜索列 summary。
- 用户可以选择 Target，且 Target 必填状态清晰。
- 用户可以选择全部特征，或搜索后多选特征。
- 用户可以选择或不选择 Subject / Group，并理解其用途。
- 用户可以在 Agent Plan 查看 YAML Preview。

### 完成判定

完成后，用户上传数据后可以完整理解数据集，并完成实验配置。

## Phase 3：Agent Plan UX

目标：让 Agent Plan 从“可编辑卡片页”变成“可信的实验计划确认页”，更像算法工程师可审阅的报告。

### 开发范围

1. Agent Plan 报告化
   - 页面结构调整为报告式信息架构。
   - 建议顺序：
     - Dataset Analysis
     - Task Understanding
     - Metric Recommendation
     - Validation Strategy
     - Model Selection
     - Planner Summary
     - Warnings
     - YAML Preview
   - 减少装饰性卡片，提升扫描效率。

2. 模型选择体验
   - 当前候选模型列表仍可编辑。
   - 删除模型需要影响 confirmed plan。
   - 添加模型不能直接添加固定模型。
   - 点击添加模型后，应出现可选列表或弹窗。
   - 用户勾选一个或多个模型并确认后，再加入候选模型。

3. Planner Summary
   - 显示 planner source。
   - 显示 selection mode。
   - 显示 trial budget。
   - 显示 fallback / warning 数量。
   - 显示当前是否为 P0 mock。

4. Planner 信息密度优化
   - 模型区补充适用原因、搜索规模、运行成本、部署友好性。
   - validation 区说明为什么推荐或选择该策略。
   - metric 区说明主指标含义和适用场景。
   - warnings 不应被隐藏在低可见性区域。

### 主要涉及文件

- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/components/YamlPreview.tsx`
- `frontend/src/styles.css`
- 可选：`frontend/src/types/p0.ts`，如果需要为 confirmed plan 增加类型

### 验收标准

- Agent Plan 第一屏能看清 dataset、task、metric、validation、models 的核心结论。
- 用户修改 task、metric、validation、models 后，点击确认会形成 confirmed plan。
- 添加模型需要用户明确选择，不会点击后自动加入固定模型。
- Planner Summary 能说明当前计划来源、mock 状态和 warnings。
- YAML Preview 可展开查看。

### 完成判定

完成后，Agent Plan 能作为 Run 前的可信确认页，而不是仅展示可变 UI 状态。

## Phase 4：Results UX

目标：让 Run 和 Results 正确反映用户确认的实验计划，并在结果页第一屏给出足够的判断信息。

### 开发范围

1. Results Summary
   - Results 顶部展示实验名称、任务类型、target、features/group、validation、budget、primary metric。
   - 显示 planner source 和 P0 mock 标记。
   - 显示 best model 和 deployment model，但不只显示 best model。

2. Top5 Models
   - Results 第一屏显示 Top5 模型。
   - 如果模型少于 5 个，则显示全部。
   - Top 模型列表应来自 mock ranking 或 confirmed plan 生成的 mock ranking。
   - 删除过的模型不应出现在 Top 模型列表中。

3. Leaderboard
   - Leaderboard 显示更多比较指标。
   - 至少包含 rank、model、primary metric、std、deployment status。
   - 可增加 mock accuracy / balanced accuracy / fit time / model size 等字段。
   - 字段必须明确是 mock 展示，不代表真实训练。

4. Run Log
   - Run 日志应与 confirmed plan 一致。
   - 日志至少覆盖：
     - dataset loaded
     - target selected
     - validation selected
     - metric selected
     - candidate models
     - mock trials completed
     - results summarized
   - 如果用户删除某模型，日志不应继续显示该模型。

5. Experiment Summary
   - Overview 中展示完整实验摘要。
   - Experiment Summary 与 Results Summary 内容一致。
   - Results 中的 metric、validation、models 与 Agent Plan confirmed plan 保持一致。

### 主要涉及文件

- `frontend/src/pages/ExperimentRunPage.tsx`
- `frontend/src/pages/ExperimentResultPage.tsx`
- `frontend/src/stores/workflowStore.ts`
- `frontend/src/types/p0.ts`
- `frontend/src/styles.css`
- 可选：`backend/app/api/routes_experiment.py`
- 可选：`backend/app/api/routes_results.py`
- 可选：`backend/app/schemas/p0.py`

### 验收标准

- Run 页面日志显示用户确认后的 metric、validation、models。
- Results 顶部显示实验摘要和 Top 模型。
- Top5 Models 不包含 Agent Plan 中删除的模型。
- Leaderboard 至少显示 3 类比较指标。
- Results 中所有实验信息与 Agent Plan confirmed plan 一致。

### 完成判定

完成后，Run 和 Results 能正确反映用户在 Agent Plan 的修改，并能让用户快速理解 mock 实验结果。

## Phase 5：UI Polish

目标：统一产品视觉和交互细节，让 P0.5 达到 P0 Freeze 前可演示、可验收的专业体验。

### 开发范围

1. Sidebar
   - 适当增加 sidebar 宽度。
   - 实验项显示状态：草稿、运行中、已完成。
   - 运行中实验和已完成实验支持展开/收起。
   - 列表区域滚动清晰。
   - Dataset Library 明确占位。

2. 字体
   - 中文优先，术语保留英文。
   - 避免中文乱码或不自然翻译。
   - 标题、label、说明文字层级统一。

3. 配色
   - 保持浅色、专业、可信风格。
   - 减少过花的卡片和装饰。
   - 警告、错误、成功状态颜色保持一致。

4. Tooltip
   - 对不易理解的字段增加 tooltip 或短说明。
   - 重点字段包括 Subject / Group、Validation、Metric、Deployment Constraint、YAML Preview。

5. Empty State
   - Plan / Run / Results 空状态文案更清楚。
   - 刷新后状态丢失时说明：P0 mock 状态仅保存在当前页面会话。
   - 提供明确返回 Home / Setup 的操作。

6. Loading
   - 上传 dataset、生成 plan、启动 run、加载 results 时有 loading 状态。
   - loading 文案应说明当前是 P0 mock 流程。
   - 禁止重复点击导致状态混乱。

7. Spacing
   - Setup、Agent Plan、Results 的表单密度更稳定。
   - 控件之间间距统一。
   - 表格、弹窗、按钮、标签不挤压。

8. Animation
   - 保留轻量 hover / transition。
   - 避免影响信息阅读的过度动画。
   - 展开/收起、弹窗进入退出保持短促、稳定。

### 主要涉及文件

- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/components/StepPills.tsx`
- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/pages/ExperimentRunPage.tsx`
- `frontend/src/pages/ExperimentResultPage.tsx`
- `frontend/src/pages/TimeSeriesPlaceholderPage.tsx`
- `frontend/src/pages/SettingsPage.tsx`
- `frontend/src/styles.css`

### 验收标准

- 页面文案统一、清晰、专业。
- 关键字段有足够说明，但不堆叠长文本。
- 空状态、加载状态、禁用状态都能解释当前状态。
- Sidebar 状态和占位入口不误导用户。
- UI polish 不破坏 P0 mock 主流程。

### 完成判定

完成后，P0.5 达到可演示、可冻结的产品体验基线。

## 预计开发顺序

1. Phase 1：Workflow
   - 先修状态机。
   - 这是后续所有页面一致性的基础。
   - 未完成前不建议进入大规模 UI 调整。

2. Phase 2：Dataset UX
   - 修 Setup 的数据理解和配置体验。
   - 重点是让用户能完成清晰、可靠的实验输入。

3. Phase 3：Agent Plan UX
   - 在 Workflow 和 Dataset 输入稳定后，整理计划确认页。
   - 确保计划修改能正确进入 confirmed plan。

4. Phase 4：Results UX
   - 基于 confirmed plan 调整 Run 和 Results。
   - 让结果页第一屏具备足够决策信息。

5. Phase 5：UI Polish
   - 最后统一视觉、文案、间距、tooltip、loading、empty state。
   - 也可穿插处理，但最终验收应放在 Phase 1-4 稳定之后。

## 预计验收顺序

1. Workflow 验收
   - 从首页进入 Setup。
   - 上传数据，生成 Agent Plan。
   - 修改 Agent Plan。
   - 启动 Run，进入 Results。
   - 点击 `开启新实验`，确认状态完全清空。
   - 再次完成一条新实验流程。

2. Dataset UX 验收
   - 上传 demo CSV。
   - 检查 Dataset Summary。
   - 打开 Raw Preview。
   - 搜索列。
   - 选择 Target。
   - 选择全部特征或搜索多选特征。
   - 选择或清空 Subject / Group。
   - 生成 Agent Plan 并查看 YAML Preview。

3. Agent Plan UX 验收
   - 检查报告化结构。
   - 修改 task、metric、validation。
   - 删除模型。
   - 添加一个或多个模型。
   - 确认 Planner Summary、Warnings、YAML Preview。
   - 点击确认并开始实验。

4. Run / Results UX 验收
   - 检查 Run 日志是否反映 confirmed plan。
   - 检查 Results Summary。
   - 检查 Top5 Models。
   - 检查 Leaderboard 多指标展示。
   - 检查 Experiment Summary 与 Agent Plan 是否一致。

5. UI Polish 验收
   - 检查 Sidebar 展开/收起和状态标签。
   - 检查文案、字体、配色、spacing。
   - 检查 tooltip、empty state、loading。
   - 检查所有页面在 P0 mock 主流程中无阻断。

## P0 Freeze 前必须完成项

P0 Freeze 前必须完成 Phase 1、Phase 2，以及 Phase 4 中的核心结果一致性。

必须完成：

- Workflow Reset。
- Home / New Experiment 统一入口。
- 运行后锁定 Setup / Agent Plan。
- Agent Plan 修改同步 Run / Results。
- Dataset Library 改为占位。
- Raw Preview。
- Dataset Summary。
- 列搜索。
- Target 必填。
- Features 多选搜索。
- Subject / Group 用途说明。
- YAML Preview。
- Results Summary。
- Top5 Models。
- Leaderboard 基础增强。
- Run Log 与 confirmed plan 一致。
- Experiment Summary 与 confirmed plan 一致。

建议完成但可视时间调整：

- Agent Plan 全量报告化。
- 添加模型弹窗/下拉多选。
- Sidebar 折叠和状态标签。
- Tooltip、Loading、Empty State、Spacing、Animation 的完整 polish。

## 建议进入 P1 的条件

满足以下条件后再进入 P1：

1. 用户可以从 Home 开始并完整跑通一条 P0 mock 实验。
2. 用户可以从任意阶段点击新建实验，并得到干净的新 workflow。
3. Setup 能让用户理解数据集并完成必要配置。
4. Agent Plan 修改会稳定传递到 Run 和 Results。
5. Run / Results 不再显示与用户确认计划冲突的信息。
6. Dataset Library、Report、真实训练、真实仓库、LLM、Settings provider 等 Later 能力都被清楚标注为非 P0.5 范围。
7. P0.5 回归验收通过：Home -> Setup -> Agent Plan -> Run -> Results -> New Experiment 可连续执行两轮且状态不污染。

不建议在 Phase 1 和 Phase 2 未完成前进入 P1。否则真实 DatasetAnalyzer、RuleBasedPlanner 和 AutoML Engine 接入时，会叠加到不稳定的前端状态机上，增加返工风险。
