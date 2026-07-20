# PRD v2.0：AI Algorithm Lab

## Agentic AutoML 算法快速验证平台

版本：v2.0  
当前阶段：MVP 方案确认版  
核心方向：Feature Table AutoML，面向算法工程师的少输入、可复现、可交付的自动化机器学习实验平台  
后续方向：时间序列建模、Python 工程导出、LLM Agent 增强、C/C++ 部署代码生成、算法知识库

---

# 1. 项目背景

算法研发过程中存在大量重复性实验工作，包括数据读取、标签选择、数据质量检查、验证策略选择、模型训练、参数搜索、模型对比、报告整理、最终模型保存和实验复现配置保存。

传统方式通常依赖算法工程师手写 Python / MATLAB / C++ 脚本，实验配置分散，模型结果难追溯，且容易出现数据泄漏、配置遗漏、结果不可复现等问题。

本项目希望开发一个面向算法工程师的 **Agentic AutoML 算法快速验证平台**：用户只需要输入少量核心实验信息，平台通过规则引擎或 LLM Agent 自动生成实验计划，再由稳定的 AutoML Engine 执行实验，最终输出模型排行榜、HTML 报告、完整复现配置和最终模型包。

---

# 2. 产品定位

本平台定位为：

> 面向算法工程师的 Agentic AutoML 实验平台。

一句话描述：

> 用户只需要定义数据集、目标列、特征列、评价指标、验证策略、实验预算和可选部署约束，平台自动生成实验计划、运行模型搜索、输出结果对比和可复现交付物。

核心原则：

1. 少输入：用户只输入必要信息。
2. Agent 增强：Agent / 规则引擎负责生成实验计划。
3. 稳定执行：AutoML Engine 只读取机器可执行配置，不直接依赖 LLM。
4. 可复现：所有实验配置、划分索引、模型结果、环境信息必须保存。
5. 结果可信：生理信号场景优先支持 Group / Subject 级验证，避免随机划分导致数据泄漏。
6. 可交付：实验完成后可保存最终模型，并在 P2 支持 Python 工程导出。

---

# 3. MVP 范围

## 3.1 MVP 实现范围

MVP 聚焦 Feature Table 建模：

- 导入已提取好的特征表。
- 支持 CSV / Excel / MAT，优先 CSV。
- 支持用户选择 target 列。
- 支持用户选择全部特征或手动选择特征列。
- 支持 subject / group 列选择，用于 LOSO / Group K-Fold。
- 平台自动判断二分类 / 多分类 / 回归。
- 平台自动推荐 metric、validation strategy、候选模型和参数搜索计划。
- 支持 RuleBasedPlanner 完整生成实验计划。
- LLM Planner 作为增强能力，可配置、可降级。
- 支持 K-Fold、Stratified K-Fold、Group K-Fold、Leave-One-Subject-Out。
- 支持 Grid Search。
- 支持 Quick / Standard / Deep 预算入口，其中 MVP 实现 Quick 和 Standard，Deep 先占位。
- Standard 支持两轮受控 Agentic AutoML。
- 支持模型排行榜、单模型详情、参数搜索结果、预测结果查看。
- 支持 HTML 报告。
- 支持保存最终模型和完整复现配置。

## 3.2 MVP 不实现范围

MVP 暂不实现：

- 完整时间序列建模。
- 连续信号切窗。
- 自动特征工程。
- 深度学习序列模型。
- Markdown 报告。
- PDF 报告。
- Python 工程导出。
- Notebook 导出。
- C/C++ 部署代码生成。
- RAG 知识库。
- 开放式多轮自主 Agent。

---

# 4. 首页信息架构

## 4.1 首页分流原则

首页不按“分类 / 回归”分流。

分类 / 回归是由 target 列自动判断的任务类型，不应作为首页入口。

首页按数据模态分流：

1. 特征表建模 Feature Table
2. 时间序列建模 Time Series

## 4.2 首页卡片一：特征表建模

标题：

```text
特征表建模
Feature Table
```

说明：

```text
导入已提取好的特征表，选择目标列和特征列，平台自动判断分类或回归任务，并生成 AutoML 实验计划。
```

适用场景：

- 一行一个样本。
- 一列一个特征。
- 一列为目标标签或目标数值。
- 已完成特征提取的睡眠分期、PPG 质量检测、呼吸事件识别、SBII / PWAD 特征表等。

按钮：

```text
开始实验
```

点击后进入：

```text
新建 Feature Table AutoML 实验
```

## 4.3 首页卡片二：时间序列建模

采用方案 B：可点击进入占位页面。

标题：

```text
时间序列建模
Time Series
```

说明：

```text
导入原始或分段时间序列信号，后续支持切窗、标签对齐、自动特征工程和序列模型。
```

适用场景：

- PPG / PSG / SpO2 / EEG / EOG / EMG。
- 连续信号。
- 分段信号样本。
- 多通道生理信号。

按钮：

```text
查看规划
```

状态标签：

```text
后续支持
```

## 4.4 时间序列占位页

页面标题：

```text
时间序列建模
后续版本支持
```

页面内容：

```text
该模块用于处理原始或分段时间序列信号。当前 MVP 阶段暂不开放，后续将支持生理信号切窗、标签对齐、自动特征工程和序列模型训练。
```

后续规划：

1. 分段时间序列数据集。
2. 连续信号数据集。
3. 自动特征工程。
4. CNN / LSTM / Transformer 等序列模型。
5. PPG / PSG / SpO2 / EEG / EOG / EMG 等生理信号场景。

按钮：

```text
返回首页
```

---

# 5. 总体流程

MVP 主流程：

```text
首页
↓
特征表建模
↓
新建 Feature Table AutoML 实验
↓
Agent / 规则引擎生成实验计划
↓
Agent Plan 页面确认
↓
实验运行
↓
实验结果页面
↓
保存最终模型 / 查看 HTML 报告
```

---

# 6. 新建 Feature Table AutoML 实验页面

## 6.1 页面目标

让用户以最少输入创建实验，同时为算法工程师保留必要高级控制能力。

## 6.2 主表单字段

### 1. 实验名称

```text
实验名称：
[自动生成，可修改]
```

默认规则：文件名 + 时间戳。

### 2. 数据集 Dataset

```text
数据集：
[选择文件]
```

MVP 支持格式：

- CSV
- Excel
- MAT

导入后显示：

- 文件名
- 文件格式
- 原始维度：行数 × 列数
- 前 20 行预览

### 3. 目标列 Target

```text
目标列：
[自动识别，下拉可修改]
```

自动识别关键词：

- label
- target
- class
- stage
- y
- result

任务类型由 target 自动判断，不在首页或主表单中手动选择。

### 4. 特征列 Features

```text
特征列：
● 使用除目标列外的全部列
○ 手动选择特征列
```

默认：使用除目标列外的全部列。

手动选择时，展示列选择表格：

```text
列名 | 数据类型 | 缺失值比例 | 唯一值数量 | 是否使用
```

目标列不可选为特征列。

subject / group 列默认不作为 feature。

### 5. subject / group 列，可选

```text
subject / group 列，可选：
[自动识别，下拉可修改]
```

提示：

```text
如果数据中包含受试者 ID、患者 ID、用户 ID、记录 ID 等分组字段，建议选择该列。
选择后平台可使用 Leave-One-Subject-Out 或 Group K-Fold 验证策略，避免同一受试者数据同时出现在训练集和测试集。
```

自动检测关键词：

- subject
- subject_id
- subj
- patient
- patient_id
- user
- user_id
- participant
- person
- record
- record_id
- case_id
- device_user

自动检测还需结合唯一值数量：

- 唯一值数量 >= 2。
- 唯一值数量明显小于样本数。
- 唯一值数量不等于样本数。
- 唯一值数量不等于 target 类别数量。

### 6. 主评价指标 Metric

```text
主评价指标：
[自动推荐，可修改]
```

默认规则：

- 二分类：F1
- 多分类：Macro F1
- 类别不平衡：Macro F1 / Balanced Accuracy
- 回归：RMSE

### 7. 验证策略 Validation Strategy

```text
验证策略：
[Agent 自动推荐，可修改]
```

验证策略支持：

1. Leave-One-Subject-Out / LeaveOneGroupOut
2. Group K-Fold
3. Stratified K-Fold
4. K-Fold
5. Holdout 70/15/15，仅快速调试，不推荐正式生理信号实验

默认推荐规则：

- 如果存在 group column 且 group 数量 <= 30：推荐 LOSO。
- 如果存在 group column 且 group 数量 > 30：推荐 Group K-Fold 5 folds，并提示 LOSO 耗时较长。
- 如果无 group column 且为分类任务：推荐 Stratified K-Fold 5 folds。
- 如果无 group column 且为回归任务：推荐 K-Fold 5 folds。
- Quick 模式可降低为 3 folds。

### 8. 实验预算 Trial Budget

```text
实验预算：
[Quick / Standard / Deep]
```

MVP：

- Quick：实现。
- Standard：实现。
- Deep：前端可显示，后续支持。

### 9. 部署约束，可选

```text
[ ] 启用嵌入式部署约束
模型部署内存上限：[512] KB
```

说明：

该约束指模型部署到嵌入式端运行时的模型大小或推理 RAM 估算占用，不是训练过程内存。

超限模型仍可训练，但不能作为推荐部署模型。

## 6.3 高级选项

高级选项默认折叠。

### 1. 模型偏好

```text
模型偏好，可选：
● Agent 自动选择模型，推荐
○ 我来指定模型
```

如果选择“我来指定模型”，显示模型复选框。

分类模型：

- Logistic Regression
- Decision Tree
- Random Forest
- SVM，数据量较大时训练可能较慢
- Gradient Boosting
- XGBoost，若已安装
- LightGBM，若已安装
- Gaussian Naive Bayes

回归模型：

- Ridge Regression
- Lasso Regression
- Decision Tree Regressor
- Random Forest Regressor
- SVR，数据量较大时训练可能较慢
- Gradient Boosting Regressor
- XGBoost Regressor，若已安装
- LightGBM Regressor，若已安装

规则：

- Agent 自动选择：Agent / 规则引擎决定候选模型。
- 用户手动指定：模型列表作为白名单锁定，Agent 不能增加或替换模型。

### 2. 补充说明，自然语言，可选

```text
补充说明：
[可选：例如优先考虑可解释性、模型轻量、重点尝试 SVM...]
```

该字段为软偏好，不是硬约束。

## 6.4 页面按钮

```text
[保存草稿]
[让 Agent 分析数据并生成实验计划]
```

---

# 7. Agent / Planner 接入策略

## 7.1 架构原则

采用：

```text
Rule-first + LLM-enhanced
```

即：

- 规则引擎是保底能力，必须完整实现。
- LLM 是增强能力，有则使用，无则降级。
- AutoML Engine 永远不直接依赖 LLM。

## 7.2 Agent 模式

Settings 页支持三种 Agent 模式：

```text
自动模式
规则模式
LLM 模式
```

含义：

- 自动模式：优先调用 LLM，失败后自动降级规则引擎。
- 规则模式：完全不调用外部 LLM。
- LLM 模式：强制使用 LLM，失败则提示错误。

默认：自动模式。

## 7.3 Provider 类型

Settings 页支持：

1. rule_based
2. openai_compatible
3. anthropic
4. ollama

OpenAI Compatible 用于兼容：

- OpenAI
- DeepSeek
- GLM / 智谱
- 公司内部 OpenAI-compatible 接口
- 其他兼容模型网关

Ollama 用于本地模型。

## 7.4 LLM 配置项

OpenAI Compatible：

```text
Base URL
API Key
Model
Temperature
Timeout
```

Anthropic：

```text
API Key
Model
Base URL，可选
```

Ollama：

```text
Base URL
Model
```

Settings 页提供：

```text
[测试连接]
```

## 7.5 数据安全原则

Agent 调用 LLM 时只允许传输数据摘要，不传原始数据。

允许发送：

- 行数
- 列数
- 列名
- 数据类型
- 缺失值比例
- 唯一值数量
- 类别分布统计
- 标签统计
- 是否类别不平衡
- 是否存在常数列
- 用户选择的 target / features / group / metric / validation / budget
- 用户自然语言 goal

禁止发送：

- 原始样本行
- 完整数据表
- 患者信息
- 原始 PSG / PPG 信号
- 个人隐私字段
- 完整标签序列
- 未脱敏的绝对文件路径

## 7.6 降级逻辑

自动模式下，如果出现以下情况，自动降级到 RuleBasedPlanner：

- API Key 未配置
- 网络超时
- LLM 调用失败
- LLM 返回格式错误
- JSON Schema 校验失败
- LLM 生成计划完全不可执行

前端提示：

```text
LLM 调用失败，已自动降级为规则模式，主流程不受影响。
```

---

# 8. RuleBasedPlanner

RuleBasedPlanner 是 MVP 必须完整实现的能力，不是占位。

职责：

1. 根据 target 判断任务类型。
2. 推荐 metric。
3. 推荐 validation strategy。
4. 推荐 preprocessing。
5. 推荐 models。
6. 推荐 search_space 规模。
7. 处理 deployment constraint。
8. 生成 experiment_plan.yaml。
9. 生成可展示给用户的解释文本。

---

# 9. Agent Plan 页面

## 9.1 页面目标

展示 Agent / 规则引擎生成的实验计划，并让用户确认。

## 9.2 页面内容

### 1. 数据分析结论

显示：

- 样本数
- 特征数
- target 列
- feature 列设置
- group 列检测结果
- 任务类型判断
- 类别分布 / 回归统计
- 缺失值情况
- 非数值特征情况
- 常数列情况
- 数据质量风险

### 2. 任务类型判断

示例：

```text
平台判断：多分类任务
判断依据：target 列 sleep_stage 为离散类别，共 5 个类别。
```

用户可以确认或修正。

### 3. group 列检测结果

如果检测到疑似 group 列：

```text
平台检测到疑似 subject / group 列：subject_id
判断依据：列名包含 subject，唯一值数量合理，每个 subject 包含多个样本。
推荐验证策略：Leave-One-Subject-Out
```

用户操作：

```text
[确认使用 subject_id]
[修改 group 列]
[不使用 group 列]
```

### 4. 验证策略推荐

展示推荐验证策略和推荐原因。

### 5. 模型计划

展示候选模型。

如果用户锁定模型，显示：

```text
模型选择方式：用户指定
Agent 将不会修改模型列表，只会为这些模型生成参数搜索计划。
```

### 6. 计划校验结果

显示 PlanValidator 结果。

绿色：全部通过。

黄色：soft warning，不阻止实验。

示例：

```text
部分模型不可用，已自动移除：
- LightGBM：依赖未安装

其余模型将继续执行。
```

红色：hard error，阻止实验。

示例：

```text
当前实验计划中没有可执行模型，请重新选择模型或切换为 Agent 自动选择。
```

## 9.3 页面按钮

```text
[返回修改]
[查看 YAML]
[确认并开始实验]
```

---

# 10. Trial Budget 执行逻辑

## 10.1 Trial 定义

一个 trial 表示一个完整 pipeline 配置的一次训练和验证，包括：

- 预处理方式
- 模型类型
- 一组模型参数
- 验证策略
- 指标计算
- 部署约束检查

如果使用 K-Fold / LOSO，一个 trial 会在多个 fold / subject split 上训练评估，并汇总均值和标准差。

## 10.2 Quick

目标：快速判断数据是否可建模。

规则：

- Agent 轮数：1
- 搜索方法：Grid Search
- 参数网格：small
- 模型范围：基础模型 + 少量强模型
- 不做二轮优化
- 不做集成

## 10.3 Standard

目标：日常正式实验，兼顾效果、时间和可复现。

Standard 采用两阶段受控 Agentic AutoML：

第 1 轮：

```text
Agent 分析数据
↓
生成初始实验计划
↓
AutoML Engine 执行全量候选模型 trial
↓
得到初步排行榜
```

第 2 轮：

```text
Agent 读取第 1 轮排行榜结果
↓
选择 Top 3 模型
↓
生成更精细参数搜索计划
↓
AutoML Engine 只对 Top 3 做二轮优化
↓
生成最终排行榜
```

规则：

- Agent 轮数：2
- 搜索方法：Grid Search
- 第 1 轮：medium search space
- 第 2 轮：refined search space
- Top K = min(3, 可执行模型数量)
- 不做开放式自动写代码
- 不做无限多轮优化
- 不做自动集成

如果启用部署约束，Top 3 选择逻辑为：

```text
性能 Top 2 + 满足部署约束的最佳模型
```

如果用户锁定模型，则第 2 轮只从用户指定模型中选择 Top K。

## 10.4 Deep

Deep 先作为后续支持入口。

后续可扩展：

- 更多 Agent 轮次
- 更大参数网格
- 特征处理策略探索
- 类别不平衡策略优化
- 集成模型
- 部署约束专项优化

---

# 11. 验证策略

MVP 支持以下验证策略：

1. Leave-One-Subject-Out / LeaveOneGroupOut
2. Group K-Fold
3. Stratified K-Fold
4. K-Fold
5. Holdout 70/15/15，仅快速调试

## 11.1 默认推荐

如果存在 group column：

- group 数量 <= 30：推荐 LOSO。
- group 数量 > 30：推荐 Group K-Fold 5 folds。

如果不存在 group column：

- 分类任务：推荐 Stratified K-Fold 5 folds。
- 回归任务：推荐 K-Fold 5 folds。

Quick 模式可默认 3 folds。

## 11.2 Holdout 定位

Holdout 70/15/15 仅用于：

- 快速调试。
- 流程跑通。
- 非生理信号一般表格任务。
- 无 group 信息的临时验证。

不作为生理信号正式实验推荐策略。

## 11.3 PlanValidator 规则

- LOSO / GroupKFold 必须指定 group_column。
- group_column 必须存在于数据表。
- group_column 不能等于 target_column。
- group_column 默认不能作为 feature。
- LOSO 至少需要 2 个 group。
- GroupKFold 的 n_splits 不能大于 group 数量。
- StratifiedKFold 要检查每个类别样本数是否至少 >= n_splits。
- KFold 要检查样本数是否至少 >= n_splits。
- 如果存在 group_column 但用户选择 Holdout，显示黄色警告。

---

# 12. 模型池与模型保护机制

## 12.1 Model Registry

平台必须维护 ModelRegistry，记录：

- 模型名称
- 显示名称
- 支持任务类型
- 是否可用
- 依赖是否安装
- 支持参数
- 标签，如轻量、可解释、高性能、训练慢等

LLM / 规则引擎生成的模型列表必须经过 ModelRegistry 校验。

## 12.2 不支持模型处理规则

- 部分模型不支持：过滤，不阻止实验。
- 所有模型不支持：hard error；如果是 LLM 自动模式，可降级规则引擎。
- 部分参数不支持：过滤参数，不过滤模型。

Agent Plan 页面显示黄色警告：

```text
部分模型不可用，已自动移除：...
```

## 12.3 SVM / SVR 大样本保护机制

SVM / SVR 默认属于模型池。

DatasetAnalyzer 检测样本量：

```text
如果样本量 > 10000 行：
Agent / 规则引擎在自动模型选择时默认移除 SVM / SVR。
```

experiment_plan.yaml 记录：

```yaml
svm_excluded_reason: dataset_too_large
row_count: 18500
threshold: 10000
user_can_override: true
```

Agent Plan 页面提示：

```text
数据集较大，SVM 已自动排除以避免训练耗时过长。如需启用，可在高级选项中手动添加。
```

用户在高级选项中手动指定 SVM / SVR 时，允许执行，但显示警告：

```text
当前数据集样本量较大，SVM 在大数据集上训练时间可能较长。你已手动选择 SVM，平台将按你的选择继续执行。
```

样本量过大只是 warning，不是 hard error。

---

# 13. PlanValidator

所有计划必须经过 PlanValidator 校验。

## 13.1 校验内容

- 模型是否存在于 ModelRegistry。
- 模型是否支持当前任务类型。
- 模型依赖是否已安装。
- 参数名称是否属于该模型支持参数。
- 参数取值是否合法。
- metric 是否支持当前任务类型。
- validation strategy 是否支持当前任务类型。
- target 是否有效。
- features 是否有效。
- group_column 是否有效。
- preprocessing 配置是否可执行。

## 13.2 soft warning

不阻止实验：

- 部分模型不可用。
- 部分模型依赖未安装。
- 部分参数不支持。
- SVM 因样本量大被自动移除。
- metric 被替换为默认值。
- validation 被替换为默认值。
- 存在 group_column 但用户选择 Holdout。

## 13.3 hard error

阻止实验：

- 过滤后无可执行模型。
- target 列无效。
- 数据为空。
- 没有可用特征列。
- LOSO / GroupKFold 未指定 group_column。
- 任务类型无法确定且用户未确认。

## 13.4 YAML 记录

所有过滤、警告、错误必须写入 YAML。

---

# 14. experiment_plan.yaml 与 experiment.yaml 职责划分

## 14.1 experiment_plan.yaml

定位：Agent / 规则引擎的规划与解释文件。

用途：

- 人类查看。
- 实验计划页展示。
- 报告生成。
- 实验复盘。
- 追溯 Agent / 规则引擎为什么这样设计。

记录：

- Agent 分析结论。
- 任务类型判断与理由。
- metric 推荐与理由。
- validation 推荐与理由。
- feature / group 检测结果。
- model 选择与排除理由。
- deployment constraint 处理。
- Planner 溯源。
- fallback 记录。
- PlanValidator 警告和过滤信息。

## 14.2 experiment.yaml

定位：AutoML Engine 的精确执行配置文件。

用途：

- AutoML Engine 唯一执行输入。
- 实验复现。
- 失败重跑。
- 单元测试。

记录：

- 数据路径。
- target。
- feature columns。
- group column。
- validation。
- split / fold 配置。
- metrics。
- preprocessing。
- models。
- search_space。
- trial_budget。
- outputs。

## 14.3 生成流程

```text
User Input + Dataset Summary
↓
AgentPlanner / RuleBasedPlanner
↓
experiment_plan.yaml
↓
PlanValidator
↓
PlanCompiler
↓
experiment.yaml
↓
AutoML Engine
```

AutoML Engine 只读取 experiment.yaml。

两个文件都保存在 configs/ 目录，并写入最终模型包。

---

# 15. 实验运行页面

MVP 实验运行页面保持简单。

显示：

- 实验运行中
- 当前阶段
- 当前模型
- 当前参数组合
- 当前 fold / subject
- 运行日志
- 已完成模型
- 失败模型

后续预留：

- 暂停
- 停止
- 实时进度条
- 资源监控
- 失败重试

---

# 16. 实验结果页面

实验完成后进入结果页面。

Tab 页：

1. 实验汇总
2. 模型对比
3. 单模型结果
4. 参数搜索结果
5. 预测结果
6. 实验配置
7. HTML 报告

## 16.1 实验汇总

显示：

- 实验名称
- 任务类型
- 数据规模
- target / features / group
- 验证策略
- 训练模型数量
- 完成状态
- 最佳性能模型
- 推荐部署模型
- 主评价指标
- Planner 来源

## 16.2 模型排行榜

字段：

- 排名
- 模型
- 主评价指标均值 ± 标准差
- 辅助指标
- 模型大小
- 推理 RAM 估算
- 部署约束是否满足
- 操作：查看详情

需要区分：

- 最佳性能模型：主评价指标最高。
- 推荐部署模型：满足部署内存约束的模型中表现最好。

## 16.3 Fold / Subject 结果

如果使用 K-Fold：

- 每个 fold 指标
- 平均值
- 标准差

如果使用 LOSO：

- 每个 subject 的测试结果
- subject_id
- 样本数
- 指标

## 16.4 单模型结果

显示：

- 模型名称
- 最佳参数
- 各 fold / subject 指标
- 平均指标
- 模型大小
- 推理 RAM 估算
- 部署约束结果
- 混淆矩阵 / 回归图表
- 每类指标
- 预测结果

操作：

```text
[保存为最终模型]
[导出当前模型结果]
[查看参数搜索过程]
```

## 16.5 参数搜索结果

字段：

- 模型
- 参数组合 ID
- 参数配置
- fold / subject 指标
- 平均指标
- 模型大小
- 部署约束是否满足
- 是否最佳参数

## 16.6 预测结果

用户选择：

```text
模型：[下拉选择]
数据集 / fold / subject：[下拉选择]
```

分类显示：

- 样本索引
- 真实标签
- 预测标签
- 是否正确
- 预测概率

回归显示：

- 样本索引
- 真实值
- 预测值
- 误差

## 16.7 实验配置

支持查看：

- experiment_plan.yaml
- experiment.yaml
- split_indices.json

---

# 17. 报告格式

## 17.1 MVP

MVP 只生成 HTML 报告，不生成 Markdown，不生成 PDF。

文件：

```text
reports/
├── report_data.json
└── report.html
```

report_data.json 是结构化报告数据。  
report.html 是主要报告文件，可浏览器打开，也可在结果页面预览。

## 17.2 P2

P2 支持 PDF 导出。

PDF 由 report.html 通过 Playwright / Chromium 打印生成，不单独维护 PDF 模板。

```text
report.html
↓
Playwright
↓
report.pdf
```

## 17.3 HTML 报告内容

包含：

1. 实验基本信息
2. 数据集信息
3. Agent / 规则引擎分析结论
4. 任务类型判断
5. 特征列 / target / group 列设置
6. 验证策略
7. Trial Budget
8. 模型列表
9. 参数搜索策略
10. 模型排行榜
11. 各模型指标
12. Fold / LOSO 结果
13. 部署约束检查
14. 最佳性能模型
15. 推荐部署模型
16. 过滤 / 降级 / 警告记录
17. 复现文件说明

---

# 18. 保存最终模型

用户在结果页点击：

```text
[保存为最终模型]
```

弹窗内容：

- 模型名称
- 参数组合
- 模型名称输入框
- 模型说明，可选
- 保存内容确认

保存内容：

- 模型文件
- 预处理 Pipeline
- 标签编码器
- 特征列列表
- 最佳参数
- 指标
- 预测结果
- experiment_plan.yaml
- experiment.yaml
- split_indices.json
- environment.txt
- report_data.json
- report.html
- README.md

目录：

```text
final_models/
└── RandomForest_sleep_stage_v1/
    ├── model.pkl
    ├── preprocess_pipeline.pkl
    ├── label_encoder.pkl
    ├── selected_features.json
    ├── best_params.yaml
    ├── metrics.json
    ├── predictions/
    ├── experiment_plan.yaml
    ├── experiment.yaml
    ├── split_indices.json
    ├── environment.txt
    ├── report_data.json
    ├── report.html
    └── README.md
```

---

# 19. Python 工程导出

优先级：P2 末尾。

MVP 不实现 Python 工程导出。

P2 中，在结果页面、HTML 报告和最终模型保存完成后，实现 Python 工程导出。

导出对象：

> 用户保存的最终模型对应的独立 Python 工程。

不导出完整 AutoML 搜索流程。

导出工程结构：

```text
exported_python_project/
├── README.md
├── requirements.txt
├── config.yaml
├── run_predict.py
├── run_evaluate.py
├── src/
│   ├── preprocess.py
│   ├── predict.py
│   ├── evaluate.py
│   ├── model_loader.py
│   └── utils.py
├── artifacts/
│   ├── model.pkl
│   ├── preprocess_pipeline.pkl
│   ├── label_encoder.pkl
│   ├── selected_features.json
│   ├── best_params.yaml
│   └── metrics.json
├── configs/
│   ├── experiment_plan.yaml
│   ├── experiment.yaml
│   └── split_indices.json
└── examples/
    └── sample_input.csv
```

---

# 20. 推荐实验目录结构

```text
Experiment_001/
├── configs/
│   ├── experiment_plan.yaml
│   ├── experiment.yaml
│   ├── split_indices.json
│   └── environment.txt
│
├── models/
│   ├── logistic_regression/
│   ├── random_forest/
│   ├── svm/
│   ├── xgboost/
│   └── lightgbm/
│
├── predictions/
│   ├── logistic_regression/
│   └── random_forest/
│
├── results/
│   ├── model_ranking.csv
│   ├── all_metrics.csv
│   ├── all_parameter_results.csv
│   ├── fold_results.csv
│   ├── subject_results.csv
│   └── deployment_check.csv
│
├── figures/
│   ├── confusion_matrix.png
│   ├── model_comparison.png
│   └── class_distribution.png
│
├── reports/
│   ├── report_data.json
│   └── report.html
│
└── logs/
    └── train.log
```

---

# 21. 后端模块设计

```text
backend/app/
├── dataset/
│   ├── loader.py
│   └── analyzer.py
│
├── planner/
│   ├── base.py
│   ├── rule_based_planner.py
│   ├── llm_planner.py
│   ├── planner_service.py
│   ├── plan_validator.py
│   ├── plan_compiler.py
│   └── schemas.py
│
├── llm/
│   ├── base.py
│   ├── openai_compatible_client.py
│   ├── anthropic_client.py
│   ├── ollama_client.py
│   └── factory.py
│
├── automl/
│   ├── engine.py
│   ├── runner.py
│   ├── model_registry.py
│   ├── search_space.py
│   ├── validation.py
│   ├── evaluator.py
│   └── deployment_check.py
│
├── reports/
│   ├── report_data_builder.py
│   └── html_report_renderer.py
│
├── exports/
│   ├── final_model_exporter.py
│   └── python_project_exporter.py
│
└── settings/
    ├── llm_settings.py
    └── settings_service.py
```

---

# 22. 开发优先级

## P0：前端主流程骨架

- 左侧布局
- 首页两张卡片
- 时间序列占位页
- 新建 Feature Table 实验页
- 数据集导入 UI
- target / features / group 字段
- metric / validation / trial budget 字段
- 高级选项
- Agent Plan 页面骨架
- 运行页骨架
- 结果页骨架

## P1：AutoML Engine 跑通

- CSV / Excel 数据读取
- DatasetAnalyzer
- RuleBasedPlanner
- experiment_plan.yaml
- PlanValidator
- PlanCompiler
- experiment.yaml
- ModelRegistry
- K-Fold / StratifiedKFold / GroupKFold / LOSO
- Grid Search
- 基础模型训练
- 结果保存

## P2：结果交付能力

- 完整结果页面
- Fold / Subject 结果
- 单模型详情
- 参数搜索结果
- HTML 报告
- 保存最终模型
- Python 工程导出，P2 末尾
- PDF 报告，P2 后续，可选

## P3：LLM Agent 增强

- OpenAI Compatible 接入
- Anthropic 接入
- Ollama 接入
- LLM Planner
- 规则降级
- 二轮优化策略增强
- 失败诊断
- 改进建议

## P4：长期扩展

- 时间序列建模
- 自动特征工程
- Notebook 导出
- C/C++ 部署代码生成
- RAG 知识库

---

# 23. Codex 实现约束

1. 不要做 8 步向导。
2. 首页按数据模态分流：Feature Table 和 Time Series。
3. 分类 / 回归由 target 自动判断。
4. 新建实验页面必须包含 target、features、group column。
5. RuleBasedPlanner 必须完整实现，不能占位。
6. LLM 不可用时主流程不能瘫痪。
7. Agent 调用 LLM 时只传数据摘要，不传原始数据。
8. AutoML Engine 只读取 experiment.yaml。
9. experiment_plan.yaml 只用于解释、审查、报告和追溯。
10. 所有计划必须经过 PlanValidator。
11. 部分模型不可用时 soft warning，不阻止实验。
12. 过滤后无可执行模型时 hard error。
13. MVP 必须支持 K-Fold、Stratified K-Fold、Group K-Fold、LOSO。
14. Holdout 70/15/15 只作为快速调试。
15. MVP 只生成 HTML 报告，不生成 Markdown 和 PDF。
16. Python 工程导出放 P2。
17. SVM / SVR 大样本保护机制必须实现。
18. 所有过滤、降级、警告信息必须写入 YAML。
