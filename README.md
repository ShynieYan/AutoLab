# AutoLab

AutoLab 是纯本地运行的结构化表格医疗算法验证与部署就绪工作台。当前包含 P1.7 实验交付主链和 P2 Alpha-1 智能辅助交付能力，支持数据分析、版本化实验方案、真实 AutoML、Evaluation Artifact、Results、History、规则型 Agent、实验复现、模型交付、算法报告与部署代码 Preview。

## 当前边界

- 支持 CSV/XLSX 结构化表格的分类与回归实验。
- 支持 K-Fold、Stratified K-Fold、Group K-Fold 等已注册验证能力。
- Agent 仍为受控规则引擎；可选 LLM 只生成解释、报告和建议草稿，不能修改方案或启动实验。
- LLM 安全网关不发送原始数据行、患者标识、工作区文件内容、本地路径或 API Key。
- P2 Alpha-1 仅生成 Python 示例与 C 接口 Preview，不生成生产级 C/C++、ONNX、TFLite，也不宣称目标设备 RAM/延迟实测。
- 后端当前同步执行，不提供 Trial/Fold 实时事件流。

## 启动

Windows 可运行：

```powershell
python run_autolab.py
```

或分别启动后端和前端：

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000

cd frontend
npm.cmd install
npm.cmd run dev
```

浏览器访问 `http://localhost:5173`。业务数据保存在本地 workspace，不配置远程仓库或云存储。

## 验证

```powershell
cd backend
python -m pytest tests -q
python -m compileall -q app tests

cd frontend
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
```

PowerShell 若禁止执行 `npm.ps1`，使用上述 `npm.cmd`；这是同一 Node/npm 安装的命令入口。

测试必须使用临时目录或显式注入的 Store 根目录，不得写入用户 workspace。Settings 中可查看本地占用；清理必须先预览，受有效实验引用的资产会被保护。

## 关键事实边界

- Run 只从已确认方案的 `confirmed_plan_id` 启动。
- Planner 推荐，Compiler 过滤，Engine 执行。
- Group 验证、Target 编码、模型过滤、Flash/RAM 和 Agent 预算语义以 `docs/Review/P1.6_Final_Internal_Review.md` 为冻结基线。
- 历史证据缺失显示“证据不足”，不会补造复现事实。
- LLM 文案明确标记为草稿并要求人工确认；Provider 不可用时自动回退规则模式。

规划与实施任务书见：

- `docs/Planning/P1.7_Scope_Review.md`
- `docs/Planning/P1.7_Implementation_Plan.md`
