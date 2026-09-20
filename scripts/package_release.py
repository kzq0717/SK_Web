#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SK_Web 生产环境自动化发包与源码隐藏脚本
功能：
  1. 前端（apps/web）：生产构建（npm run build），确保无 sourcemap 泄露。
  2. 后端（apps/api）：将 Python 源码编译为字节码（.pyc）或 C 扩展动态库（.pyd/.so），
     彻底删除所有 .py 源文件，保护核心商业逻辑。
  3. 资产与配置整合：整合 Nginx 配置、生产启动脚本与部署文档。
  4. 自动归档：生成带时间戳的生产发布 zip 压缩包。
"""

import os
import sys
import shutil
import argparse
import subprocess
import compileall
import zipfile
from datetime import datetime
from pathlib import Path


def log_info(msg: str):
    print(f"\033[94m[INFO]\033[0m {msg}")


def log_success(msg: str):
    print(f"\033[92m[SUCCESS]\033[0m {msg}")


def log_warn(msg: str):
    print(f"\033[93m[WARN]\033[0m {msg}")


def log_error(msg: str):
    print(f"\033[91m[ERROR]\033[0m {msg}")


def get_project_dirs():
    script_dir = Path(__file__).resolve().parent
    root_dir = script_dir.parent
    web_dir = root_dir / "apps" / "web"
    api_dir = root_dir / "apps" / "api"
    nginx_dir = root_dir / "nginx"
    return root_dir, web_dir, api_dir, nginx_dir


def build_frontend(web_dir: Path, output_web_dist: Path):
    log_info("=" * 50)
    log_info("1. 开始构建前端生产包 (apps/web)...")

    if not web_dir.exists():
        raise FileNotFoundError(f"未找到前端目录: {web_dir}")

    # 检查 npm
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    try:
        subprocess.run([npm_cmd, "--version"], capture_output=True, check=True, shell=(sys.platform == "win32"))
    except Exception:
        raise RuntimeError("未在系统 PATH 中检测到 npm，请先安装 Node.js 与 npm！")

    # 检查 node_modules
    if not (web_dir / "node_modules").exists():
        log_info("正在执行 npm install 安装前端依赖...")
        subprocess.run([npm_cmd, "install"], cwd=str(web_dir), check=True, shell=(sys.platform == "win32"))

    # 执行构建
    log_info("执行 npm run build...")
    ret = subprocess.run([npm_cmd, "run", "build"], cwd=str(web_dir), check=True, shell=(sys.platform == "win32"))
    if ret.returncode != 0:
        raise RuntimeError("前端 npm run build 失败！")

    dist_src = web_dir / "dist"
    if not dist_src.exists():
        raise FileNotFoundError(f"未找到前端构建产物: {dist_src}")

    # 复制到 release 目录
    if output_web_dist.exists():
        shutil.rmtree(output_web_dist)
    shutil.copytree(dist_src, output_web_dist)

    # 验证并清理任何残留的 .map 文件
    map_files = list(output_web_dist.rglob("*.map"))
    if map_files:
        log_warn(f"发现 {len(map_files)} 个 .map 文件，正在彻底删除以隐藏前端原始代码...")
        for mf in map_files:
            mf.unlink()

    total_files = sum(1 for _ in output_web_dist.rglob("*") if _.is_file())
    log_success(f"前端构建完成！共计 {total_files} 个静态资源文件已写入: {output_web_dist}")


def compile_backend_pyc(target_app_dir: Path):
    log_info("正在将后端 Python 源码编译为字节码 (.pyc) 并清除 .py 源文件...")
    
    # 使用 legacy=True 将 .pyc 生成在与 .py 相同目录下（非 __pycache__）
    # optimize=1 移除 assert 语句并进行基础优化
    compileall.compile_dir(str(target_app_dir), force=True, legacy=True, optimize=1, quiet=1)

    py_count = 0
    pyc_count = 0

    # 删除所有 .py 源文件
    for py_file in list(target_app_dir.rglob("*.py")):
        py_file.unlink()
        py_count += 1

    # 递归清理任何残留的 __pycache__ 目录
    for cache_dir in list(target_app_dir.rglob("__pycache__")):
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir, ignore_errors=True)

    # 统计生成的 .pyc 文件
    for pyc_file in target_app_dir.rglob("*.pyc"):
        pyc_count += 1

    log_success(f"后端代码保护处理完成：已编译并生成 {pyc_count} 个 .pyc 文件，已彻底移除 {py_count} 个 .py 源码文件！")


def compile_backend_cython(target_app_dir: Path):
    log_info("尝试使用 Cython 将关键模块编译为 C 扩展动态库 (.pyd / .so)...")
    try:
        import Cython
        from setuptools import setup
        from Cython.Build import cythonize
    except ImportError:
        log_warn("未检测到 Cython 或 setuptools，自动降级为 pyc 字节码编译模式...")
        compile_backend_pyc(target_app_dir)
        return

    # 查找所有需要编译的 py 模块
    py_files = [str(p) for p in target_app_dir.rglob("*.py") if p.name != "__init__.py"]
    if not py_files:
        compile_backend_pyc(target_app_dir)
        return

    try:
        # 执行 cythonize 编译
        setup(
            ext_modules=cythonize(
                py_files,
                compiler_directives={"language_level": "3"},
                quiet=True,
            ),
            script_args=["build_ext", "--inplace"],
        )
        # 清理 .c 与 .py
        for p in py_files:
            c_file = Path(p).with_suffix(".c")
            if c_file.exists():
                c_file.unlink()
            Path(p).unlink()
        log_success("Cython C 扩展编译完成！")
    except Exception as e:
        log_warn(f"Cython 编译出错 ({e})，自动回退到标准 pyc 编译模式...")
        compile_backend_pyc(target_app_dir)


def build_backend(api_dir: Path, output_api_dir: Path, mode: str = "pyc"):
    log_info("=" * 50)
    log_info(f"2. 开始打包后端生产包 (apps/api)，保护模式: [{mode}]...")

    if not api_dir.exists():
        raise FileNotFoundError(f"未找到后端目录: {api_dir}")

    target_app_dir = output_api_dir / "app"
    if target_app_dir.exists():
        shutil.rmtree(target_app_dir)

    # 1. 复制 app 代码目录
    src_app_dir = api_dir / "app"
    log_info(f"复制应用核心代码: {src_app_dir} -> {target_app_dir}")
    shutil.copytree(src_app_dir, target_app_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))

    # 2. 编译并隐藏源码
    if mode == "cython":
        compile_backend_cython(target_app_dir)
    else:
        compile_backend_pyc(target_app_dir)

    # 3. 复制依赖文件与配置模板
    for fname in ["requirements.txt", ".env.example"]:
        src_file = api_dir / fname
        if src_file.exists():
            shutil.copy2(src_file, output_api_dir / fname)
            log_info(f"已包含配置文件: {fname}")

    # 4. 创建必要的 storage 运行时目录
    storage_dir = output_api_dir / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    # 5. 生成生产环境启动脚本
    _generate_backend_launch_scripts(output_api_dir)


def _generate_backend_launch_scripts(output_api_dir: Path):
    # Windows 启动脚本
    bat_content = """@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ===================================================
echo   SK Platform 生产后端 API 服务启动程序
echo ===================================================

if not exist ".env" (
    if exist ".env.example" (
        echo [提示] 首次启动，正在根据 .env.example 创建 .env...
        copy /Y ".env.example" ".env" >nul
    )
)

where python >nul 2>&1
if errorlevel 1 (
    echo [错误] 未在系统 PATH 中找到 python 命令，请先安装 Python 3.10+！
    pause
    exit /b 1
)

echo [SK API] 正在启动 Uvicorn 高性能生产服务 (端口: 8000)...
echo [SK API] 访问文档地址: http://127.0.0.1:8000/docs
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
pause
"""
    (output_api_dir / "start-api.bat").write_text(bat_content, encoding="utf-8")

    # Linux 启动脚本
    sh_content = """#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "==================================================="
echo "  SK Platform 生产后端 API 服务启动程序 (Linux)"
echo "==================================================="

if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    echo "[提示] 首次启动，正在根据 .env.example 创建 .env..."
    cp .env.example .env
fi

PY="python3"
if ! command -v python3 >/dev/null 2>&1; then
    PY="python"
fi

echo "[SK API] 正在启动 Uvicorn 服务 (端口: 8000, 进程数: 4)..."
exec $PY -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
"""
    sh_path = output_api_dir / "start-api.sh"
    sh_path.write_text(sh_content, encoding="utf-8")
    try:
        sh_path.chmod(0o755)
    except Exception:
        pass


def setup_configs_and_docs(root_dir: Path, nginx_dir: Path, output_dir: Path):
    log_info("=" * 50)
    log_info("3. 准备 Nginx 配置与部署说明文档...")

    # 1. 复制 Nginx 配置文件
    output_nginx = output_dir / "nginx"
    output_nginx.mkdir(parents=True, exist_ok=True)
    if (nginx_dir / "sk.conf").exists():
        shutil.copy2(nginx_dir / "sk.conf", output_nginx / "sk.conf")
        log_info("已同步 Nginx 配置文件: nginx/sk.conf")

    # 2. 生成生产部署说明文档 README_DEPLOY.md
    deploy_doc = """# SK Platform 生产环境部署手册

本文档说明如何将打包后的无源码生产发布包部署到 Linux 或 Windows 生产服务器。

---

## 目录结构说明

```text
release/
├── api/                   # 后端生产环境（已编译为 .pyc 字节码，无 .py 源码）
│   ├── app/               # 核心字节码模块
│   ├── storage/           # 运行时文件上传与生成存储目录
│   ├── requirements.txt   # 后端依赖列表
│   ├── .env.example       # 环境变量示例
│   ├── start-api.bat      # Windows 启动脚本
│   └── start-api.sh       # Linux 启动脚本
├── web/
│   └── dist/              # 前端生产静态资源（无 sourcemap，已极致压缩混淆）
│       ├── index.html
│       └── assets/
├── nginx/
│   └── sk.conf            # 推荐的 Nginx 反向代理配置
└── README_DEPLOY.md       # 本部署说明文档
```

---

## 部署方案（推荐：Nginx + Systemd/Uvicorn）

### 1. 服务器环境要求
- **操作系统**：Ubuntu 20.04+ / Debian 11+ / CentOS 8+ / Windows Server 2019+
- **Python**：Python 3.10 或更高版本
- **Web 服务器**：Nginx 1.18+

---

### 2. 后端部署步骤 (Linux)

#### 步骤 1：准备虚拟环境与安装依赖
```bash
cd /var/www/sk-platform/api

# 创建 Python 虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 安装生产依赖
pip install --upgrade pip
pip install -r requirements.txt
```

#### 步骤 2：配置环境变量
```bash
cp .env.example .env
# 编辑 .env 修改数据库连接、密钥等
nano .env
```

#### 步骤 3：配置 Systemd 系统自启守护进程
创建服务文件 `/etc/systemd/system/sk-api.service`：
```ini
[Unit]
Description=SK Platform Backend API Service
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/sk-platform/api
ExecStart=/var/www/sk-platform/api/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4
Restart=always
RestartSec=5
EnvironmentFile=/var/www/sk-platform/api/.env

[Install]
WantedBy=multi-user.target
```

启动并启用开机自启：
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now sk-api
sudo systemctl status sk-api
```

---

### 3. 前端与 Nginx 部署步骤

#### 步骤 1：部署前端静态文件
将 `web/dist` 下的文件复制到服务器静态目录，例如 `/var/www/sk-platform/web/dist`。

#### 步骤 2：配置 Nginx
将 `nginx/sk.conf` 复制到 Nginx 配置目录：
```bash
sudo cp /var/www/sk-platform/nginx/sk.conf /etc/nginx/conf.d/sk.conf
```

根据实际路径调整 `sk.conf` 中的前端 root 路径与域名：
```nginx
server {
    listen 80;
    server_name your-domain.com; # 替换为您的域名或 IP

    # 前端静态页面托管
    location / {
        root /var/www/sk-platform/web/dist;
        try_files $uri $uri/ /index.html;
    }

    # API 接口反向代理至后端 Uvicorn
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 60m;
        proxy_read_timeout 120s;
    }

    # 健康检查端点
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
    }
}
```

测试并重载 Nginx：
```bash
sudo nginx -t
sudo systemctl reload nginx
```

---

### 4. 源码保护说明
- **后端代码**：所有业务逻辑已预先编译为 Python 字节码（`.pyc`），所有原始 `.py` 文件已完全清除。在生产服务器上运行无明文源码。
- **前端代码**：已关闭 SourceMap，原始 `.ts`/`.tsx` 文件不随包分发，所有 JavaScript 已混淆并压缩。
"""
    (output_dir / "README_DEPLOY.md").write_text(deploy_doc, encoding="utf-8")
    log_success("已成功生成生产部署手册: README_DEPLOY.md")


def create_zip_archive(output_dir: Path, archive_name: str | None = None) -> Path:
    log_info("=" * 50)
    log_info("4. 创建发布压缩包...")
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if not archive_name:
        archive_name = f"SK_Web_release_{timestamp}.zip"

    zip_path = output_dir.parent / archive_name
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                file_path = Path(root) / file
                # 相对 output_dir 的路径
                arcname = file_path.relative_to(output_dir.parent)
                zipf.write(file_path, arcname)

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    log_success(f"发布压缩包创建完成！")
    log_success(f"文件位置: {zip_path}")
    log_success(f"压缩包体积: {size_mb:.2f} MB")
    return zip_path


def main():
    parser = argparse.ArgumentParser(description="SK_Web 生产发包与源码隐藏工具")
    parser.add_argument(
        "--mode",
        choices=["pyc", "cython"],
        default="pyc",
        help="后端源码保护模式: pyc(默认字节码编译并移除源码，零外部依赖), cython(编译为 C 扩展 .so/.pyd)",
    )
    parser.add_argument(
        "--output-dir",
        default="release",
        help="输出发布目录相对路径 (默认: release)",
    )
    parser.add_argument("--skip-web", action="store_true", help="跳过前端构建")
    parser.add_argument("--skip-api", action="store_true", help="跳过后端打包")
    parser.add_argument("--no-zip", action="store_true", help="不生成 zip 压缩包")
    args = parser.parse_args()

    root_dir, web_dir, api_dir, nginx_dir = get_project_dirs()
    output_dir = (root_dir / args.output_dir).resolve()

    print("\n" + "=" * 60)
    print("      SK Platform 生产环境发包与源码保护工具")
    print("=" * 60)
    log_info(f"项目根目录: {root_dir}")
    log_info(f"输出发布目录: {output_dir}")
    log_info(f"后端保护模式: {args.mode}")
    print()

    # 初始化输出目录
    output_dir.mkdir(parents=True, exist_ok=True)
    output_web_dist = output_dir / "web" / "dist"
    output_api_dir = output_dir / "api"
    output_api_dir.mkdir(parents=True, exist_ok=True)

    # 1. 前端构建
    if not args.skip_web:
        build_frontend(web_dir, output_web_dist)
    else:
        log_info("已跳过前端构建 (--skip-web)")

    # 2. 后端构建与源码隐藏
    if not args.skip_api:
        build_backend(api_dir, output_api_dir, mode=args.mode)
    else:
        log_info("已跳过后端打包 (--skip-api)")

    # 3. 部署配置与文档
    setup_configs_and_docs(root_dir, nginx_dir, output_dir)

    # 4. 打包压缩
    zip_path = None
    if not args.no_zip:
        zip_path = create_zip_archive(output_dir)

    print("\n" + "=" * 60)
    log_success("恭喜！生产发布包打包完毕！")
    log_info(f"发布目录: {output_dir}")
    if zip_path:
        log_info(f"分发压缩包: {zip_path}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
