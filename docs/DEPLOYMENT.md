# SK Platform 生产环境部署与源码保护手册

本文档详细介绍如何使用项目自带的独立发包工具将 **SK Platform** 打包为**无源码**的生产发布包，并在 Linux 或 Windows 生产服务器上进行部署。

---

## 1. 架构与源码保护原理

生产环境推荐采用 **Nginx + Uvicorn + Systemd** 架构：

```
[ 用户客户端 / 浏览器 ]
         │
         ▼ (HTTP/HTTPS: 80 / 443)
┌──────────────────────────────────────────────┐
│                    Nginx                     │
│  ┌────────────────────┐ ┌──────────────────┐ │
│  │ 前端静态资源 (dist) │ │ /api 反向代理    │ │
│  │ (已混淆/无源码图)   │ │ (端口 8000)      │ │
│  └────────────────────┘ └─────────┬────────┘ │
└───────────────────────────────────┼──────────┘
                                    ▼
┌──────────────────────────────────────────────┐
│          Uvicorn 生产服务 (Python)           │
│  - 源码已编译为字节码 (.pyc) 或 C 扩展 (.so) │
│  - 彻底移除了所有 .py 原始源文件             │
└──────────────────────────────────────────────┘
```

### 源码保护机制
1. **前端保护（`apps/web`）**：
   - Vite 生产构建时强制设置 `build.sourcemap: false`。
   - 所有 TypeScript/React 代码经 esbuild/terser 深度压缩与标识符混淆，浏览器中无法查看到原始 `.tsx` 源码。
2. **后端保护（`apps/api`）**：
   - **`pyc` 模式（默认，零外部依赖）**：利用 Python 原生 `compileall` 将所有 `.py` 编译为 `.pyc` 字节码，并彻底删除原始 `.py` 文件及 `__pycache__` 目录。Python 解释器可直接加载运行 `.pyc` 文件，无需暴露任何明文代码。
   - **`cython` 模式（高安全性）**：将 Python 代码转译为 C 代码并编译为操作系统底层二进制动态库（Linux 为 `.so`，Windows 为 `.pyd`），逆向难度等同于逆向 C/C++ 动态库。

---

## 2. 一键发包操作

在开发机或 CI/CD 构建机器上执行发包脚本：

### 2.1 Windows 环境
双击运行项目根目录下的：
```bat
scripts\build-release.bat
```
或在终端中指定参数：
```bat
python scripts\package_release.py --mode pyc
```

### 2.2 Linux / macOS 环境
```bash
chmod +x scripts/build-release.sh
./scripts/build-release.sh
```

### 2.3 常用发包命令行参数
| 参数 | 说明 | 示例 |
|:---|:---|:---|
| `--mode pyc` | （默认）将 Python 编译为字节码并删除 `.py` 源码 | `python scripts/package_release.py --mode pyc` |
| `--mode cython` | 尝试使用 Cython 编译为二进制 `.so`/`.pyd`（环境不满足时自动回退） | `python scripts/package_release.py --mode cython` |
| `--skip-web` | 仅打包后端 | `python scripts/package_release.py --skip-web` |
| `--skip-api` | 仅打包前端 | `python scripts/package_release.py --skip-api` |
| `--no-zip` | 不生成最终的 `.zip` 压缩包 | `python scripts/package_release.py --no-zip` |
| `--output-dir <path>` | 自定义发布目录（默认 `release/`） | `python scripts/package_release.py --output-dir dist_release` |

发包成功后，将在根目录下生成 `release/` 文件夹及带时间戳的 `SK_Web_release_YYYYMMDD_HHMMSS.zip` 压缩包。

---

## 3. 生产服务器部署 (Linux / Ubuntu 20.04+ 示例)

### 3.1 准备工作
将生成的 `SK_Web_release_*.zip` 上传至生产服务器，解压至目标目录（如 `/var/www/sk-platform`）：
```bash
sudo mkdir -p /var/www/sk-platform
sudo unzip SK_Web_release_*.zip -d /var/www/sk-platform
cd /var/www/sk-platform
```

### 3.2 安装系统工具与 Python 环境
```bash
# 1. 更新软件包
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx pandoc

# 2. 创建 Python 虚拟环境并安装依赖
cd /var/www/sk-platform/release/api
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3.3 配置环境变量
```bash
cp .env.example .env
nano .env
```
主要修改项：
- `MYSQL_HOST`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DB`：生产数据库连接信息。
- `STORAGE_ROOT`：指定上传与生成文件的绝对路径（如 `/var/www/sk-platform/release/api/storage`）。
- `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`：大模型接口配置（支持 DeepSeek、OpenAI、阿里通义千问、本地 Ollama 等），用于字帖智能搜词与生成。若不填则自动使用内置离线高质量分级词库。

### 3.4 配置 Systemd 守护进程 (后端自启)
创建服务文件 `/etc/systemd/system/sk-api.service`：
```ini
[Unit]
Description=SK Platform Backend API Service
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/sk-platform/release/api
ExecStart=/var/www/sk-platform/release/api/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4
Restart=always
RestartSec=5
EnvironmentFile=/var/www/sk-platform/release/api/.env

[Install]
WantedBy=multi-user.target
```

启动服务并设置开机自启：
```bash
# 赋予 www-data 用户存储目录的读写权限
sudo chown -R www-data:www-data /var/www/sk-platform/release/api/storage

# 启用并启动服务
sudo systemctl daemon-reload
sudo systemctl enable --now sk-api
sudo systemctl status sk-api
```

### 3.5 配置 Nginx (反向代理与前端静态托管)
将 `release/nginx/sk.conf` 复制到 Nginx 配置目录：
```bash
sudo cp /var/www/sk-platform/release/nginx/sk.conf /etc/nginx/conf.d/sk.conf
```

编辑 `/etc/nginx/conf.d/sk.conf`，根据实际情况配置域名及前端路径：
```nginx
server {
    listen 80;
    server_name your-domain.com; # 替换为您的域名或公网 IP

    # 1. 前端静态资源
    location / {
        root /var/www/sk-platform/release/web/dist;
        try_files $uri $uri/ /index.html;
    }

    # 2. 后端 API 反向代理
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 60m;
        proxy_read_timeout 120s;
    }

    # 3. 健康检查
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
    }
}
```

测试配置并平滑重启 Nginx：
```bash
sudo nginx -t
sudo systemctl reload nginx
```

---

## 4. 生产服务器部署 (Windows Server 示例)

1. 解压发布包到指定目录（如 `D:\sk-platform`）。
2. 安装 Python 3.10+ 并安装 `requirements.txt`。
3. 复制并配置 `.env` 文件。
4. 双击运行 `release\api\start-api.bat` 即可启动后端。
   - 若需注册为 Windows 后台服务，可使用 [NSSM (Non-Sucking Service Manager)](https://nssm.cc/) 将 `start-api.bat` 注册为系统服务。
5. 前端静态文件可使用 Windows 版 Nginx 或 IIS 托管。

---

## 5. 运维与排错指南

| 常见现象 | 可能原因 | 解决办法 |
|:---|:---|:---|
| 接口报 502 Bad Gateway | 后端 Uvicorn 服务未启动或崩溃 | 执行 `sudo systemctl status sk-api` 查看服务状态，检查 `api/storage/logs/sk-platform.log` 日志 |
| 前端页面空白或 404 | Nginx 前端 root 路径配置错误 | 确认 `sk.conf` 中的 `root` 路径与实际 `release/web/dist` 路径完全匹配 |
| 文件上传失败（413 Payload Too Large） | Nginx 上传大小限制过小 | 确认 Nginx 配置了 `client_max_body_size 60m;` |
| PDF/DOCX 导出异常 | 服务器缺少系统 Pandoc | 执行 `pandoc -v` 验证是否安装，未安装请执行 `sudo apt install pandoc` |
| 无法加载数据库 | `.env` 配置有误或数据库未授权 | 检查 `.env` 中的数据库用户名密码，确认 MySQL 用户具备访问权限 |
