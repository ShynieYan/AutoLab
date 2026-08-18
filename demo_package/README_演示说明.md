# AutoLab Daily Demo Web Package

本目录用于 Windows 本地网页版演示，不是 EXE，也不会修改业务数据、Git 状态或远程仓库。

## 推荐启动

1. 确认项目已完整复制到本机。
2. 双击 `check_env.bat`。
3. 环境通过后双击 `start_demo.bat`。
4. 浏览器打开 `http://127.0.0.1:5176/`。
5. 演示结束后双击 `stop_demo.bat`。

默认是开发模式，适合当前开发电脑。

## 生产构建模式

在命令提示符中执行：

```bat
start_demo.bat production
```

该模式会执行前端生产构建，再使用 Node.js 内置模块托管 `frontend/dist`；API 请求仍转发至本地 Backend。它不需要额外安装静态服务器。

## 演示数据

- `demo_data/uat_imbalanced_classification.csv`：合成的不平衡分类数据。
- `demo_data/uat_regression.csv`：合成的回归数据。
- `demo_workspace/demo_manifest.json`：推荐保留的三个演示 Run，不包含 API Key。

当前保留实验覆盖分类、回归、Agent 自动优化、DeepSeek 审计、报告与模型交付。当前没有失败实验，失败页展示空状态属于正常情况。

## 日志与停止

- Backend 日志：`logs/backend.out.log`、`logs/backend.err.log`
- Frontend 日志：`logs/frontend.out.log`、`logs/frontend.err.log`
- `stop_demo.bat` 只按本次启动记录中的端口监听 PID 关闭进程，不按名称批量杀进程。
- 如果端口 8011 或 5176 已占用，启动会停止并提示，不会自动关闭占用进程。

## 安全边界

- 不复制 `.env`、API Key、Token 或本地 LLM 设置。
- 不包含真实患者数据或公司数据。
- 不包含 `workspace/proposals` 的原始 LLM 记录。
- DeepSeek Key 需要在目标电脑的设置页重新配置；离线时使用规则自动优化。
