# AutoLab Agent V2-1：模型级搜索空间与复杂度优化验收报告

日期：2026-07-22

## 1. 完成总结

Agent 已从“候选模型与预算档位调整”扩展为可审计、可校验、真实进入 Engine 的模型级参数空间优化。新增动作包括：扩大参数范围、收窄参数范围、降低模型复杂度、提高模型复杂度。每次模型级调整均生成结构化 Plan Delta，经授权检查、Validator 和 Compiler 后写入 Candidate Plan；下一轮 Engine 从 Candidate Plan 读取新网格，不存在只改 UI 的旁路。

原有安全边界和停止条件保持不变：最多 3 轮（含 Baseline）、最多 100 Trial、最长运行时间、连续 2 轮无明显提升、达标停止、预算不足停止、无合法动作停止。Dataset、Target、Group、Metric、Validation 仍为锁定字段，LLM 不能创建 Action 或启动 Run。

## 2. 支持模型与参数协议

| 模型 | 可调参数 | 参数类型 | 调节方向 |
|---|---|---|---|
| Logistic Regression | `C` | 浮点枚举 | C 增大提高复杂度 |
| Ridge | `alpha` | 浮点枚举 | alpha 减小提高复杂度 |
| Decision Tree（分类/回归） | `max_depth`, `min_samples_leaf` | 整数枚举 | 深度增大或叶样本减小提高复杂度 |
| Random Forest（分类/回归） | `n_estimators`, `max_depth`, `min_samples_leaf` | 整数枚举 | 树数/深度增大提高复杂度 |
| Gradient Boosting（分类/回归） | `n_estimators`, `max_depth`, `learning_rate` | 整数/浮点枚举 | 树数/深度增大提高复杂度 |
| XGBoost（分类/回归，依赖可用时） | `n_estimators`, `max_depth`, `learning_rate` | 整数/浮点枚举 | 同上 |
| SVM | `C`, `gamma`, `kernel` | 浮点/字符串枚举 | C、gamma 增大通常提高复杂度 |
| SVR | `C`, `gamma`, `epsilon` | 浮点枚举 | C、gamma 增大或 epsilon 减小提高复杂度 |
| KNN（分类/回归） | `n_neighbors`, `weights` | 整数/字符串枚举 | 邻居数减小提高局部复杂度 |
| Gaussian Naive Bayes | `var_smoothing` | 浮点枚举 | 按受控安全值调节 |
| Linear Regression | 暂不支持 | — | 页面明确显示“当前版本暂不支持该模型的参数空间自动调整。” |

协议集中定义每个参数的 quick/standard 默认范围、可扩大范围、安全允许值和复杂度方向。自由参数名、非法类型、超出安全值均被 Validator 拒绝。

## 3. Agent 决策与新增动作

- `expand_model_search_space`：最优参数位于边界，或 Top 模型接近且仍有探索价值时扩大目标参数范围。
- `narrow_model_search_space`：稳定性恶化且不存在更直接的复杂度下降动作时，围绕较优区域收窄范围。
- `reduce_model_complexity`：CV 标准差恶化、Flash/模型大小风险时降低复杂度。
- `increase_model_complexity`：主指标稳定提升但未达目标、且证据和预算允许时适度提高复杂度。
- 连续弱模型仍优先淘汰，避免对低价值模型继续扩大搜索。
- 无法映射为合法动作的 Insight 保留风险说明，并展示“已识别风险，但当前版本暂无自动处理动作。”

本阶段没有实现动态 Trial 分配。

## 4. Plan Delta 与真实执行链路

每个模型级 Delta 包含：操作类型、目标模型、目标参数、调整前范围、调整后范围、调整原因、证据来源、预计 Trial 增量、授权结果、Validator 结果、Compiler 结果。

执行链路：

`Evaluation / Insight → Agent 规则 → Plan Delta → Candidate Plan → 授权检查 → Validator → Compiler → Run Config → Engine 参数网格`

Trial 预估基于调整后真实网格大小。若下一轮会突破 Session 的 100 Trial 或用户授权预算，则不创建下一轮 Run。

## 5. Run 页面展示

Optimization Round 的 Agent 日志新增“参数空间调整”卡片，中文展示：模型、参数、调整前范围、调整后范围、原因、预计 Trial 变化、授权/校验/编译结果，以及“已在本轮真实 Run 生效”。默认不展示原始 Action ID、JSON 或内部协议字段。

页面仍保留六步自动执行流程：数据预处理、特征工程、模型训练、结果评估、自动优化、代码生成；Baseline 与 Optimization 轮次分开展示。

## 6. 自动化验收结果

- Random Forest 边界扩展：Delta 写入 Candidate Plan，下一轮 Engine 实际使用扩展后的 `max_depth` 网格。
- Ridge 线性模型：Engine 实际使用调整后的 `alpha` 网格。
- CV 标准差恶化：生成降低复杂度动作。
- Flash 风险：生成降低复杂度动作。
- 非法参数名、非法值、越界值：Validator 拒绝。
- 预算超限：阻止创建下一轮 Run。
- 不支持模型：返回明确中文原因。
- quick→standard、增加模型、淘汰模型：回归测试通过。
- Target、Group、Metric、Validation 锁定与 LLM 权限边界：既有回归测试通过。
- 停止条件 V1：既有回归测试通过。

执行结果：

- Backend：`pytest tests -q` → **250 passed**（71.00s）
- Backend：`python -m compileall -q app tests` → **通过**
- Frontend：`npm test` → **95 passed**
- Frontend：`npm run typecheck` → **通过**
- Frontend：`npm run build` → **通过**（1645 modules transformed）

## 7. 当前仍不支持的优化能力

- 动态 Trial 分配及跨模型自适应预算调度
- 少数类 Recall 专项自动优化
- 连续参数优化、贝叶斯优化或任意自由搜索空间
- 自动改变模型池或训练算法
- 自动修改 Dataset、Target、Group、Metric、Validation 或特征语义
- LLM 直接创建 Action、修改 Plan 或启动 Run
- 自动部署、设备实测、ONNX/TFLite、生产级 C/C++

## 8. 主要修改文件

后端核心：

- `backend/app/automl/parameter_space.py`
- `backend/app/automl/search_space.py`
- `backend/app/automl/runner.py`
- `backend/app/automl/config_schema.py`
- `backend/app/agent/schemas.py`
- `backend/app/agent/service.py`
- `backend/app/planner/schemas.py`
- `backend/app/planner/plan_validator.py`
- `backend/app/planner/plan_compiler.py`

前端核心：

- `frontend/src/components/run/AgentRunWorkspace.tsx`
- `frontend/src/components/agent/agentPresentation.ts`
- `frontend/src/types/p0.ts`
- `frontend/src/styles.css`

测试：

- `backend/tests/agent/test_v21_parameter_space.py`
- `backend/tests/agent/test_real_engine_e2e.py`
- `backend/tests/agent/test_service.py`
- `frontend/tests/agentPresentation.test.ts`
- `frontend/tests/agentFirstProduct.test.ts`

## 9. 浏览器人工验收手册

### 场景 A：Random Forest 边界扩大

1. 启动后端和前端，进入“新建自动优化任务”。
2. 上传分类或回归 CSV，确认 Target、Metric、Validation。
3. 只选择 Random Forest，预算选择 quick；目标设置为高于 Baseline、但允许继续一轮。
4. 授权并启动任务。
5. 在 Round 2 的“参数空间调整”中核对目标模型、参数、前后范围、原因与 Trial 变化。
6. 确认授权、Validator、Compiler 均显示通过，并显示“已在本轮真实 Run 生效”。
7. 核对本轮训练记录中出现新增参数值，且锁定字段未变化。

### 场景 B：Ridge 参数调整

1. 使用回归数据，只选择 Ridge。
2. 让 Baseline 未达目标并进入 Round 2。
3. 核对 `alpha` 调整的 Plan Delta 与下一轮真实 Trial 参数。

### 场景 C：预算与安全边界

1. 将授权 Trial 设到不足以容纳调整后网格的值。
2. 确认系统不启动下一轮，并以中文显示预算不足。
3. 确认 Target、Group、Metric、Validation 前后完全一致。
4. 在 LLM 建议入口确认只能生成建议/草案，不能直接创建参数 Action 或启动 Run。

### 场景 D：不支持模型

1. 选择 Linear Regression 并触发下一轮决策。
2. 核对页面明确显示“当前版本暂不支持该模型的参数空间自动调整。”，不得伪造参数 Delta。

## 10. 浏览器自动验收说明

本次已完成真实 Engine 与前端构建/组件测试。重启本地服务后，Codex 浏览器工具因 localhost URL 安全策略拒绝继续访问，未绕过策略。因此最终可视化点击验收需按上述手册由用户在前端完成；这不影响自动化测试与真实 Engine 执行链路的通过结论。
