# Post-Agent Core UI Consolidation Freeze

- 冻结日期：2026-07-27
- 冻结范围：Results 页面收敛、实验交付入口、复现与审计、运行后设置锁定、左侧边栏与历史实验入口
- 建议提交信息：`refine: consolidate results workspace and sidebar navigation`
- 状态：完整自动化测试通过，等待人工确认后执行本地 commit 与 tag

## 1. 冻结结论

本轮已达到可冻结状态。未在冻结验收阶段新增功能或修改业务实现；仅重新运行完整测试、审查 Git 工作区并生成本报告。

### Results 四个 Tab

结果页一级 Tab 固定为：

1. 实验结论
2. 模型评估
3. 实验交付
4. 复现与审计

原“实验设计”已收敛为实验结论中的简版实验口径，以及复现与审计中的高级证据；原“运行审计”已并入复现与审计。失败且无有效结果时仍保留模型评估说明和复现与审计入口。

### 实验交付

实验报告、模型交付包、部署验证和部署代码 Preview 已集中到“实验交付”。模型评估不再承载交付操作。历史交付物可加载，尚未生成的交付物按能力状态提供创建入口或明确禁用原因。

### 复现与审计

复现证据摘要默认展示 Plan ID / Revision、数据集与方案指纹、随机种子、切分指纹、Validation / Group、停止原因以及失败/过滤/调整数量。Confirmed Plan、Manifest、Compiler Feedback 和完整技术日志折叠为高级证据。失败实验从历史入口默认进入“复现与审计”。

### 运行后设置锁定

实验进入运行阶段后，设置与方案确认页面转为只读，并显示创建新实验草案的替代路径。后端对已进入 running / completed / failed 状态的方案阻止重新生成或重新确认，并返回冲突错误；Agent session / Round 启动会推进方案运行状态，防止运行事实被后续覆盖。

### 左侧边栏收敛

侧栏保留：

- 新建自动优化任务
- 实验中心
- 运行中 / 已完成 / 失败及数量徽标
- 最近实验
- 统一设置入口
- P2 Alpha · Preview 需人工确认

“自主优化”及多个重复设置/资产入口继续隐藏。实验中心状态由侧栏快捷入口触发，页面内部不展示额外状态下拉框。

### Experiment Detail 兼容性

实验中心每行已收敛为一个状态化动作：

- 已完成：查看结果，进入四 Tab Results 页面
- 运行中 / 排队中：查看运行，进入 Run 页面
- 失败：查看失败详情，进入复现与审计

最近实验使用同一分流规则。既有 Experiment Detail hash 深链接仍可恢复；历史运行数据加载失败时保留旧详情页作为兼容兜底。

### Agent V2 主链

未修改训练算法、Planner、Compiler、Validator 或 Evaluation 算法。本次累计后端变更仅涉及运行后方案状态锁定和生命周期保护。Agent 创建、授权、Dry Run、Round、预算、Guardrail、少数类动作、Trial 分配、停止原因及状态恢复相关回归测试均通过。

## 2. 完整测试结果

### Backend

| 命令 | 结果 |
|---|---|
| `pytest tests -q` | 通过：274 passed，67.26s |
| `python -m compileall -q app tests` | 通过，无错误输出 |

### Frontend

| 命令 | 结果 |
|---|---|
| `npm test` | 通过：112 passed，0 failed |
| `npm run typecheck` | 通过 |
| `npm run build` | 通过；Vite 5.4.21，1647 modules transformed |

生产构建生成的 `frontend/dist/` 已被 `.gitignore` 排除，不应提交。

## 3. Git 工作区分类

### 应提交源码

Backend：

- `backend/app/agent/service.py`
- `backend/app/setup/confirmation.py`

Frontend：

- `frontend/src/app/App.tsx`
- `frontend/src/components/ChatSidebar.tsx`
- `frontend/src/components/results/resultNavigation.ts`
- `frontend/src/components/setup/ExperimentSettingsPanel.tsx`
- `frontend/src/components/setup/PlanProposalPanel.tsx`
- `frontend/src/pages/AgentPlanPage.tsx`
- `frontend/src/pages/ExperimentHistoryPage.tsx`
- `frontend/src/pages/ExperimentResultPage.tsx`
- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/stores/experimentLock.ts`
- `frontend/src/stores/setupSession.ts`
- `frontend/src/styles.css`

### 应提交测试

- `backend/tests/agent/test_service.py`
- `backend/tests/api/test_setup_v2_routes.py`
- `backend/tests/setup/test_plan_confirmation.py`
- `frontend/tests/experimentLock.test.ts`
- `frontend/tests/p17UatNavigation.test.ts`
- `frontend/tests/resultNavigation.test.ts`
- `frontend/tests/resultsConsolidation.test.ts`
- `frontend/tests/sidebarSimplification.test.ts`

### 应提交文档

- `docs/Post-Agent-Core-UI-Consolidation-Freeze-2026-07-27.md`

### 应排除运行产物

以下内容已被忽略，不应加入提交：

- `frontend/dist/`
- `frontend/node_modules/`
- `backend/.venv/`
- `backend/workspace/`
- `workspace/experiments/`
- `workspace/final_models/`
- `workspace/reports/`
- `workspace/code_previews/`
- `workspace/settings/`
- `workspace/suggestions/`
- UAT 数据与各类 `*.log`

### 应排除缓存与临时文件

- `.pytest_cache/`
- `__pycache__/`
- `*.pyc`
- `*.tmp`
- `.idea/`
- `.codex/`

### 应排除私密配置

- `.env`
- `workspace/settings/`
- 本地 LLM、密钥、Token 或工作区配置

当前未跟踪文件仅为 `experimentLock.ts` 和三份对应前端测试；均属于本次冻结源码/测试。对受控源码与测试进行常见密钥模式扫描，未发现应提交的明文密钥。Git 忽略规则已覆盖 `.env` 和本地设置目录。

## 4. 修改规模摘要

冻结报告生成前，已跟踪差异为 18 个文件，约 443 行新增、117 行删除；另有 4 个应提交的未跟踪源码/测试文件。变更集中在：

- Results 信息架构和四 Tab 内容分布
- 交付物读取与创建入口
- 复现证据及高级审计信息
- 运行后设置/方案锁定
- 历史实验与 Results / Run 的入口分流
- 侧栏状态入口、最近实验和统一设置
- 对应后端与前端回归测试

## 5. 风险与冻结边界

1. 旧 Experiment Detail 仍作为已有深链接和数据加载失败时的兼容兜底，尚未与 Results 合并；这是有意保留的兼容边界。
2. 历史实验进入 Results 前依赖 Run 状态与摘要接口；摘要缺失时 Results 会降级到基础结果接口，Run 状态加载失败时才回退旧详情页。
3. 部署代码仍为 Preview，不代表生产可部署代码；本轮未做生产化。
4. LLM Proposal 不在冻结范围，本轮未进入或扩展。
5. 当前工作区尚未提交。提交前应按本报告清单精确暂存，避免把忽略目录或本地配置强制加入 Git。
6. Git 提示部分文件下次写入时可能从 LF 转为 CRLF；当前 `git diff --check` 通过，但提交前仍应避免无关的全文件换行重写。

## 6. 后续推荐任务

1. 人工确认冻结报告与 `git diff` 后，使用建议提交信息创建本地 commit。
2. commit 完成后再创建本地冻结 tag；tag 名称由产品/版本规范确认。
3. 单独规划 Results 与 Experiment Detail 的长期统一，不在本次冻结提交中继续扩展。
4. 单独规划历史 Results 的稳定可分享路由，避免依赖内存态，同时保持旧深链接兼容。
5. 在后续独立阶段评估部署代码 Preview 的生产化、安全审查和目标运行时矩阵。

本报告不授权 push 或远程上传。等待用户确认后方可执行本地 commit 与 tag。
