# P0 一键启动

可以在项目根目录直接运行 `run_autolab.py` 启动 P0。

```bash
python run_autolab.py
```

脚本会自动执行：

- 创建 `backend/.venv`，如果还不存在
- 使用 `backend/.venv` 中的 Python 安装 `backend/requirements.txt`
- 使用 `backend/.venv` 中的 Python 启动后端：`python -m uvicorn app.main:app --reload --port 8010`
- 如果 `frontend/node_modules` 不存在，执行 `npm install`
- 启动前端：`npm run dev -- --host 127.0.0.1 --port 5175`
- 打开浏览器访问 `http://127.0.0.1:5175`

运行期间不要关闭该 Python 脚本窗口。停止脚本时，它会尽量关闭后端和前端子进程。

P0 仍然只包含工程骨架、页面路由、主流程 UI 和 mock API，不包含真实训练、LLM 接入、HTML 报告生成或 P1 功能。

说明：`run_autolab.py` 只在创建虚拟环境时使用当前运行脚本的 Python。虚拟环境创建完成后，后端依赖安装和 `uvicorn` 启动都固定使用 `backend/.venv/Scripts/python.exe`，Linux/macOS 下对应 `backend/.venv/bin/python`。

## 常见问题

如果安装后端依赖时出现 PyPI SSL 错误，例如：

```text
SSLError(SSLEOFError...)
Could not fetch URL https://pypi.org/simple/fastapi/
```

如果看到 `ProxyError('Cannot connect to proxy.')`，通常是本机环境变量或 pip 配置里存在失效代理。

这不是虚拟环境选错了，而是当前网络、代理或证书环境无法稳定访问 PyPI。脚本会使用 pip isolated 模式，显式传入 `--proxy=` 禁用 pip 代理，并清理常见代理环境变量，然后按顺序尝试：

1. 默认 PyPI
2. 清华 PyPI 镜像
3. 阿里云 PyPI 镜像
4. 默认 PyPI + trusted-host

如果全部失败，需要检查本机网络、代理、公司证书策略，或先手动把依赖安装到 `backend/.venv`。
