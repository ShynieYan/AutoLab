# P0.5 Final Acceptance Checklist

用途：P0.5 Final Freeze 最终人工测试记录。

测试日期：20260712

测试人员：shynieYan

测试环境：本地电脑

## 1. 首页验收

### 1.1 首页默认展示

- 操作步骤：
  1. 打开 AutoML Lab。
  2. 点击左侧 `AutoML Lab`。
  3. 观察首页内容。
- 预期结果：
  - 页面回到 `Start a new experiment`。
  - 首页副标题显示 `Auto ML 自动验证平台`。
  - 首页仅提供 `Feature Table AutoML` 和 `Time Series AutoML` 两个主入口。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

### 1.2 开启新实验入口

- 操作步骤：
  1. 在任意页面点击左侧 `开启新实验`。
  2. 观察页面跳转和状态变化。
- 预期结果：
  - workflow 被 reset。
  - 页面返回 `Start a new experiment`。
  - 不继承上一次实验的 dataset、draft、plan、confirmedPlan、run、result。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

### 1.3 首页入口路由

- 操作步骤：
  1. 点击 `Feature Table AutoML`。
  2. 返回首页。
  3. 点击 `Time Series AutoML`。
  4. 点击 `Dataset Library`。
- 预期结果：
  - `Feature Table AutoML` 进入 Setup。
  - `Time Series AutoML` 进入占位页，不进入 Setup。
  - `Dataset Library` 进入 P0 占位页，不进入 Setup。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

## 2. Dataset上传验收

### 2.1 CSV 上传

- 操作步骤：
  1. 进入 `Feature Table AutoML`。
  2. 上传一个合法 CSV 文件。
  3. 等待 Dataset Summary 展示。
- 预期结果：
  - 上传成功。
  - 后端通过 DatasetAnalyzer 读取真实 CSV。
  - 页面展示文件名、文件大小、行数、列数。
  - 不出现 mock 数据覆盖真实数据。
- PASS/FAIL记录位置：
  - 结果：需要显示完整文件路径
  - 备注：无

### 2.2 XLSX 上传

- 操作步骤：
  1. 在 Setup 页面上传一个合法 XLSX 文件。
  2. 等待 Dataset Summary 展示。
- 预期结果：
  - 上传成功。
  - 后端通过 DatasetAnalyzer 读取真实 XLSX。
  - 页面展示文件名、文件大小、行数、列数。
- PASS/FAIL记录位置：
  - 结果：支持csv、excel、和mat但现在只有csv和excel
  - 备注：无

### 2.3 非法文件上传

- 操作步骤：
  1. 上传不支持格式或损坏文件。
  2. 观察错误提示。
- 预期结果：
  - 上传失败时页面显示明确错误。
  - 不进入 Agent Plan。
  - 不污染已有 workflow state。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

## 3. Dataset分析验收

### 3.1 Dataset Summary

- 操作步骤：
  1. 上传合法数据集。
  2. 查看 Dataset Summary。
- 预期结果：
  - 展示 filename。
  - 展示 file size。
  - 展示 rows。
  - 展示 columns。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

### 3.2 Dataset Preview

- 操作步骤：
  1. 上传合法数据集。
  2. 查看 Dataset Preview。
  3. 点击 `预览全部`。
- 预期结果：
  - 默认预览前 5 行。
  - `预览全部` 打开独立 Full Dataset Preview 页面区域，不是居中 Modal。
  - Full Dataset Preview 顶部有标题栏。
  - 可关闭并返回 Setup。
  - 表格支持横向和纵向滚动。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

### 3.3 Target / Group 候选识别

- 操作步骤：
  1. 上传包含 `target`、`label`、`class`、`outcome` 或 `y` 等列名的数据。
  2. 上传包含 `subject`、`patient`、`user`、`group` 或 `id` 等列名的数据。
  3. 查看 Setup 实验定义区域。
- 预期结果：
  - 页面展示候选目标列。
  - 页面展示疑似 Group 列。
  - 如果检测到候选目标列，Target 自动填入。
  - 如果检测到疑似 Group 列，Subject / Group 自动填入。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

## 4. Setup验收

### 4.1 必填字段控制

- 操作步骤：
  1. 不上传 Dataset。
  2. 上传 Dataset 但清空 Target。
  3. 切换 Features 为自选但不勾选任何特征。
  4. 观察 `Generate Plan` 按钮。
- 预期结果：
  - Dataset、Target、Features 均为必填。
  - 必填条件不满足时 `Generate Plan` 不可点击。
  - 必填条件满足后 `Generate Plan` 可点击。
- PASS/FAIL记录位置：
  - 结果：PASS
  - 备注：无

### 4.2 Features 选择

- 操作步骤：
  1. 打开 Features 下拉框。
  2. 选择 `全部特征`。
  3. 切换为自选特征并勾选多个特征。
- 预期结果：
  - 支持 `全部特征`。
  - 支持自选多选。
  - Target 列不会作为 Feature 被选择。
  - 选择状态在生成 Plan 前保持一致。
- PASS/FAIL记录位置：
  - 结果：需要解决，Features自选页面被Advanced Options挡住
  - 备注：无

### 4.3 实验策略

- 操作步骤：
  1. 查看 Metric。
  2. 查看 Validation Strategy。
  3. 查看 Trial Budget。
  4. 查看模型偏好。
  5. 查看内存配置。
- 预期结果：
  - Metric 默认 AI 自动选择，用户可手动下拉选择。
  - Validation Strategy 默认 AI 自动选择，用户可手动下拉选择。
  - 模型偏好支持 Agent 自动选择和自选模型。
  - 内存配置单位为 KB。
  - 内存配置支持不限制、256、512、1024、2048 和自定义输入。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 5. Agent Plan验收

### 5.1 Planner 调用

- 操作步骤：
  1. 完成 Setup。
  2. 点击 `Generate Plan`。
  3. 进入 Agent Plan。
- 预期结果：
  - 前端调用真实 Planner API。
  - Agent Plan 使用 RuleBasedPlanner 返回的 ExperimentPlan。
  - 不显示无限 loading。
  - 失败时显示错误状态和重试入口。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 5.2 Agent Plan 内容

- 操作步骤：
  1. 查看 Agent Plan 页面各模块。
- 预期结果：
  - 展示 Dataset Analysis。
  - 展示 Task Understanding。
  - 展示 Metric Recommendation。
  - 展示 Validation Strategy。
  - 展示 Model Selection。
  - 展示 Planner Details。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 5.3 Compiler Feedback 预览

- 操作步骤：
  1. 查看 Agent Plan 中模型推荐。
  2. 如果 Planner 推荐 SVM，观察执行预览。
- 预期结果：
  - Planner 推荐模型和 Engine 可执行模型有明确区分。
  - `Filtered` 模型显示过滤原因。
  - 用户能理解 `Planner recommends / Compiler filters / Engine executes`。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 6. Run验收

### 6.1 启动 Run

- 操作步骤：
  1. 在 Agent Plan 点击 `确认方案并开始实验`。
  2. 观察页面跳转和 Run 状态。
- 预期结果：
  - 前端调用 `POST /api/run/start`。
  - 传入 confirmedPlan 中的 ExperimentPlan 快照。
  - 页面进入 Run。
  - workflow lifecycle 进入 Running 或 Finished。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 6.2 Run 页面状态

- 操作步骤：
  1. 查看 Run 页面。
  2. 查看日志。
  3. 查看模型状态。
- 预期结果：
  - Run 页面展示真实 Run API status。
  - 展示 backend logs。
  - 展示 Executed Models。
  - 展示 Filtered Models。
  - 展示 Failed Models。
  - Filtered Models 不被标记为 Failed Models。
  - 当前后端为同步执行，不模拟虚假 progress、trial、fold。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 6.3 Run 完成

- 操作步骤：
  1. 等待 Run 完成。
  2. 点击 `查看实验结果`。
- 预期结果：
  - Run 完成后状态为 completed。
  - 能进入 Results 页面。
  - workflow result 保存真实 ExperimentRunResult。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 7. Results验收

### 7.1 Experiment Summary

- 操作步骤：
  1. 进入 Results 页面。
  2. 查看 Overview。
- 预期结果：
  - Results 使用真实 ExperimentRunResult。
  - 展示 experiment name。
  - 展示 dataset。
  - 展示 task。
  - 展示 validation。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 7.2 Best Model

- 操作步骤：
  1. 查看 Results 顶部 Best Model 区域。
- 预期结果：
  - 展示 best_model。
  - 展示 best_score。
  - 展示 metric。
  - best_score 与 Leaderboard 第一名一致。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 7.3 Leaderboard

- 操作步骤：
  1. 点击 `Leaderboard` tab。
  2. 查看模型排名表。
- 预期结果：
  - 展示 rank。
  - 展示 model。
  - 展示 score。
  - 展示 metric。
  - 展示 best_params。
  - 展示 fit time。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 7.4 Model Details

- 操作步骤：
  1. 点击 `Model Details` tab。
  2. 查看每个模型详情。
- 预期结果：
  - 展示每个完成模型的 best score。
  - 展示 best params。
  - 展示 fold scores。
  - 展示 trial 列表。
  - 展示每个 trial 的 params 和 mean score。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 7.5 Failed Models

- 操作步骤：
  1. 查看 Overview 中 Failed Models。
  2. 如有训练失败模型，查看错误原因。
- 预期结果：
  - Failed Models 仅表示 Engine 训练失败。
  - Filtered Models 不出现在 Failed Models 中。
  - 无训练失败时显示明确 empty state。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 7.6 Compiler Feedback

- 操作步骤：
  1. 查看 Overview 或 Configuration 中 Compiler Feedback。
- 预期结果：
  - 展示 Executed Models。
  - 展示 Filtered Models。
  - 展示 Filtering Reason。
  - 如 Validation 被 Compiler 调整，展示调整前后值和原因。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 8. Error场景验收

### 8.1 Planner 失败

- 操作步骤：
  1. 停止或断开后端服务。
  2. 在 Setup 点击 `Generate Plan`。
- 预期结果：
  - 页面停留在 Setup 或 Agent Plan 错误状态。
  - 不无限显示 loading。
  - 显示错误原因。
  - 提供重试或返回修改配置入口。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 8.2 Run API 失败

- 操作步骤：
  1. 使用会导致 Run 失败的配置，或停止后端后点击开始实验。
  2. 查看 Run 页面。
- 预期结果：
  - Run 页面显示 failed。
  - 显示 Run API 返回的错误或日志。
  - 不自动跳转到 Results。
  - 不把 Filtered Models 当作 Failed Models。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 8.3 Results 未就绪

- 操作步骤：
  1. 在没有成功 Run 的情况下进入 Results。
- 预期结果：
  - 显示 empty state。
  - 提示需要先完成 Run。
  - 不显示 mock 结果。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 9. Workflow状态验收

### 9.1 Reset 清理状态

- 操作步骤：
  1. 完成一次从 Setup 到 Results 的实验。
  2. 点击 `AutoML Lab`。
  3. 再次点击 `Feature Table AutoML`。
- 预期结果：
  - dataset 被清空。
  - draft 被清空。
  - plan 被清空。
  - confirmedPlan 被清空。
  - runStatus 被清空。
  - result 被清空。
  - 新实验不继承旧实验状态。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 9.2 Run 后只读

- 操作步骤：
  1. 完成 Agent Plan 并启动 Run。
  2. 返回 Setup。
  3. 返回 Agent Plan。
- 预期结果：
  - Setup 为只读状态。
  - Agent Plan 为只读状态。
  - 用户不能继续修改已确认实验配置。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

### 9.3 confirmedPlan 一致性

- 操作步骤：
  1. 在 Agent Plan 修改 metric、validation 或 models。
  2. 点击确认方案并开始实验。
  3. 查看 Run 和 Results。
- 预期结果：
  - Run 使用 confirmedPlan。
  - Results 使用 confirmedPlan 和真实 ExperimentRunResult。
  - 不继续读取 draft。
  - Agent Plan 修改能反映到 Run / Results。
- PASS/FAIL记录位置：
  - 结果：______
  - 备注：______

## 最终结论

- 首页验收：______
- Dataset上传验收：______
- Dataset分析验收：______
- Setup验收：______
- Agent Plan验收：______
- Run验收：______
- Results验收：______
- Error场景验收：______
- Workflow状态验收：______

最终验收结论：

- [ ] PASS，可以冻结 P0.5
- [ ] NEEDS FIX，需要修复后重新验收

验收人签名：____________

验收日期：____________
