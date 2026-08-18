# AutoLab 异机演示准备说明

## 推荐顺序

明天汇报优先使用已经验证过的当前开发电脑。异机方案用于提前彩排后的备用机器，不建议在现场临时安装环境、修改配置或重新运行大实验。

## 目标电脑准备

目标 Windows 电脑需要提前准备：

- Python 3，以及 `backend/requirements.txt` 中的依赖；
- Node.js 和 npm；
- 完整 AutoLab 项目；
- `demo_package/demo_data`；
- 经确认的 `backend/workspace` 演示记录与交付物。

复制后先运行 `demo_package/check_env.bat`，再运行 `demo_package/start_demo.bat`。生产构建模式使用：

```bat
demo_package\start_demo.bat production
```

## Workspace 与安全

- DeepSeek Key 不随包复制，需要在目标电脑设置页重新配置。
- 不复制 `.env`、Token、本地 LLM 设置和未经确认脱敏的 Proposal 原文。
- 不复制真实患者数据或公司敏感数据。
- 如果现场网络不可用，切换到“规则自动优化”模式。
- 已完成实验应提前打开 Results、模型评估、实验交付和运行审计，确认资源可读。

## 汇报前检查

1. 运行环境检查通过；
2. 首页能打开；
3. 分类与回归 CSV 可选择；
4. 实验中心显示三个保留的演示实验；
5. 已完成实验可进入 Results；
6. 模型评估排行榜可见；
7. 实验报告、模型包、部署验证和代码 Preview 状态可见；
8. DeepSeek 审计证据可展开；
9. `stop_demo.bat` 能关闭本次启动的进程。

## 应急方案

- 服务启动失败：查看 `demo_package/logs`。
- 端口被占用：不要直接批量结束进程，确认占用程序后再处理。
- 网络不可用：使用规则自动优化模式和已完成实验。
- 环境无法恢复：打开 `docs/Demo/AutoLab_Static_Demo.html`。
- 静态页仍不可用：使用现有 Word 截图与汇报讲稿。

## 关于 EXE

明天前不建议制作 EXE。简易 EXE 启动器仍需要管理 Python、Node、端口、日志和 Workspace；真正桌面版还需要 Electron 或 Tauri 的安装包、升级、安全签名和跨机器测试，风险明显高于本地网页版。
