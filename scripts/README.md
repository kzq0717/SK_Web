# SK Platform 运行脚本

用于本地开发时启动、停止、重启前后端。

## Windows

在资源管理器中双击，或在终端进入 `scripts` 目录执行：

```bat
start-all.bat
restart-all.bat
stop-all.bat

start-api.bat
restart-api.bat
stop-api.bat

start-web.bat
restart-web.bat
stop-web.bat
```

- 后端/前端会打开独立黑色窗口（标题：`SK-API`、`SK-WEB`）。
- 停止脚本通过端口 `8000` / `5173` 结束进程。

## macOS / Linux

```bash
chmod +x scripts/*.sh
./scripts/start-all.sh
./scripts/restart-all.sh
./scripts/stop-all.sh
```

后台日志与 PID：`scripts/.run/`

## 地址

| 服务 | URL |
|------|-----|
| 前端 | http://127.0.0.1:5173 |
| API 文档 | http://127.0.0.1:8000/docs |
| 健康检查 | http://127.0.0.1:8000/health |

## 前置条件

1. `apps/api` 已创建 venv 并 `pip install -r requirements.txt`
2. `apps/web` 可执行 `npm install`（脚本也会在缺失 `node_modules` 时自动安装）
3. MySQL 已按 `docs/INSTALL.md` 配置，`.env` 已填写
