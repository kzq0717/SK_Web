# SK Platform 安装与依赖说明

本文说明 Python 包（pip）、Node 依赖，以及 **不同操作系统** 下系统工具（Pandoc、Poppler、Tesseract 等）的安装方法。

---

## 1. 环境要求

| 组件 | 建议版本 |
|------|----------|
| Python | 3.10+（推荐 3.11 / 3.12） |
| Node.js | 18+（前端开发 / 构建） |
| MySQL | 5.7+ / 8.x |
| 操作系统 | Windows 10+、macOS、Linux |

---

## 2. Python 依赖（pip）

后端目录：`apps/api`

```bash
cd apps/api
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt
```

### 2.1 requirements.txt 包说明

| 包名 | 用途 |
|------|------|
| `fastapi` | Web API 框架 |
| `uvicorn[standard]` | ASGI 服务器 |
| `sqlalchemy` | ORM |
| `pymysql` | MySQL 驱动 |
| `cryptography` | 加密相关（pymysql 等依赖） |
| `python-multipart` | 文件上传 |
| `aiofiles` | 异步文件 IO |
| `pydantic` / `pydantic-settings` | 配置与校验 |
| `python-dotenv` | `.env` 加载 |
| `alembic` | 数据库迁移（预留） |
| `pypdf` | PDF 读页、抽文本、抽图 |
| `pdfplumber` | PDF 文本/字符样式/表格 |
| `python-docx` | 生成 / 回退 DOCX |
| `Pillow` | 处理 PDF 内嵌图片写入 DOCX |

> **注意**：`pandoc` **不能** 通过 `pip install pandoc` 安装为完整转换引擎。pip 上的包装器（如 pypandoc）仍依赖系统已安装的 Pandoc 可执行文件。

### 2.2 复制环境变量

```bash
cp .env.example .env
```

常用项：

```bash
# 数据库
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=sk
MYSQL_PASSWORD=sk_password
MYSQL_DB=sk_platform

# 存储与支付
STORAGE_ROOT=./storage
PAYMENT_ENABLED=false
PRICE_PER_PAGE=1.0

# Pandoc 路径（Windows 找不到命令时填写）
# PANDOC_PATH=C:\Program Files\Pandoc\pandoc.exe

# 翻译
TRANSLATE_PROVIDER=auto
GOOGLE_TRANSLATE_API_KEY=
```

---

## 3. 系统工具：Pandoc

Pandoc 用于 Markdown / HTML ↔ DOCX、HTML、部分 PDF 导出等。**PDF 读入不依赖 Pandoc**（使用 pypdf / pdfplumber）。

### 3.1 Windows

1. 打开官网安装包：https://pandoc.org/installing.html  
2. 下载 Windows 安装程序并安装。  
3. 安装时勾选 **Add to PATH**（若未勾选，需手动加入 PATH 或配置 `PANDOC_PATH`）。  
4. **新开** CMD / PowerShell，验证：

```bat
pandoc -v
where pandoc
```

若命令不可用，在 `apps/api/.env` 中指定：

```env
PANDOC_PATH=C:\Program Files\Pandoc\pandoc.exe
```

然后重启 uvicorn。

**可选（包管理器）**：

```bat
winget install --id JohnMacFarlane.Pandoc
```

或使用 [Chocolatey](https://chocolatey.org/)：

```bat
choco install pandoc
```

### 3.2 macOS

```bash
# Homebrew（推荐）
brew install pandoc

pandoc -v
```

### 3.3 Linux

**Debian / Ubuntu：**

```bash
sudo apt update
sudo apt install -y pandoc
pandoc -v
```

**Fedora：**

```bash
sudo dnf install -y pandoc
```

**Arch：**

```bash
sudo pacman -S pandoc
```

**通用（官方包）**：https://github.com/jgm/pandoc/releases

---

## 4. 可选系统工具

### 4.1 Poppler（pdftotext / pdfinfo / pdftohtml / pdftoppm）

提升 PDF 文本版式与扫描件渲染质量；**非必须**（无 Poppler 时会走 pypdf/pdfplumber）。

| 系统 | 安装 |
|------|------|
| Windows | 下载 [poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases)，解压后将 `Library\bin` 加入 PATH |
| macOS | `brew install poppler` |
| Debian/Ubuntu | `sudo apt install -y poppler-utils` |
| Fedora | `sudo dnf install -y poppler-utils` |

验证：

```bash
pdftotext -v
pdfinfo -v
```

### 4.2 Tesseract OCR（扫描件 PDF）

| 系统 | 安装 |
|------|------|
| Windows | 安装 [UB-Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)，勾选中文语言包，加入 PATH |
| macOS | `brew install tesseract tesseract-lang` |
| Debian/Ubuntu | `sudo apt install -y tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-eng` |

验证：

```bash
tesseract --version
tesseract --list-langs
```

### 4.3 LaTeX（仅当目标格式为 PDF 且走 pandoc 引擎时）

可选：`lualatex` / `xelatex` / `pdflatex`（如 TeX Live / MiKTeX）。无 LaTeX 时导出 PDF 可能回退为 HTML。

---

## 5. 前端（Node.js）

```bash
cd apps/web
npm install
npm run dev      # 开发：http://localhost:5173
npm run build    # 生产构建 → dist/
```

主要新增前端依赖（已写入 `apps/web/package.json`）：

- `docx`：在浏览器/桌面端纯前端直接生成标准 Word（`.docx`），供 **成长纪念册**（`/growth-album`）导出使用。
- `lucide-react`：成长纪念册编辑栏与排版面板图标。
- `electron` / `electron-builder`（`devDependencies`）：可选，用于将前端打包成双击即可运行的 Windows `.exe` 桌面端。

生产环境只需托管 `dist` 静态文件，**运行机不必长期安装 Node.js**（构建机需要）；且 **成长纪念册**（`/growth-album`）纯前端离线可用，无需启动后端 API 与 MySQL。

### 5.1 打包为 Windows 可执行程序（`.exe`，双击直接运行）

#### 1) 仅打包「孩子成长纪念册」独立版（不依赖整套工程）

```bash
cd apps/web
npm install
npm run build:album                # 仅构建成长纪念册静态产物 → apps/web/dist-album/
npm run build:album:exe            # 绿色单文件免安装版 → apps/web/release-album/GrowthAlbum-Standalone-Windows-Portable-0.1.0.exe
# 或生成向导安装版：
npm run build:album:exe:installer  # 安装程序 → apps/web/release-album/GrowthAlbum-Standalone-Windows-Setup-0.1.0.exe
```

- 使用独立入口 `growth-album.html` 与 `vite.album.config.ts`，仅打包成长纪念册界面及 `docx` 导出引擎，不引入知识图谱、题库、文件转换、顶部导航或任何后端接口依赖。
- 打包产物位于 `apps/web/release-album/`，可直接拷贝到任意未安装 Node.js / Python 的 Windows 10/11 电脑双击运行。

#### 2) 打包 SK Platform 完整版前端

```bash
cd apps/web
npm install
npm run build:exe            # 生成绿色单文件免安装版 → apps/web/release/SK-GrowthAlbum-Windows-Portable-0.1.0.exe
# 或生成向导安装版：
npm run build:exe:installer  # 生成安装程序 → apps/web/release/SK-GrowthAlbum-Windows-Setup-0.1.0.exe
```

- 完整版产物位于 `apps/web/release/`，默认打开 `/growth-album`（成长纪念册），若本机同时启动了后端（`http://127.0.0.1:8000`），会自动代理 `/api/*`，可从顶部导航切换全部平台功能。
- 仓库同时提供了 `.github/workflows/build-windows-exe.yml`：在 GitHub **Actions → Build Windows EXE & Release → Run workflow** 可选择 `standalone` / `full` / `both` 直接云端构建并下载独立版或完整版 `.exe`（Artifacts）；推送 `v*` 标签（或手动勾选 `publish_release` 并填写 `release_tag`）会自动发布到仓库 **Releases** 页面。

---

## 6. 数据库

```sql
CREATE DATABASE sk_platform DEFAULT CHARACTER SET utf8mb4;
CREATE USER 'sk'@'%' IDENTIFIED BY 'sk_password';
GRANT ALL ON sk_platform.* TO 'sk'@'%';
FLUSH PRIVILEGES;
```

表结构在 API 启动时由 SQLAlchemy `create_all` 自动创建（演示用；生产建议 Alembic 迁移）。

---

## 7. 启动检查清单

```bash
# 后端
cd apps/api
source .venv/bin/activate   # Windows: .venv\Scripts\activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 前端（另一终端）
cd apps/web
npm run dev
```

| 检查项 | 命令 / 地址 |
|--------|-------------|
| API 健康 | http://localhost:8000/health |
| API 文档 | http://localhost:8000/docs |
| 前端 | http://localhost:5173 |
| Pandoc | `pandoc -v` 或配置 `PANDOC_PATH` |
| 日志 | `apps/api/storage/logs/sk-platform.log`（按日滚动） |

---



---

## 7.1 启动 / 重启脚本

项目提供 Windows（`.bat`）与 macOS/Linux（`.sh`）脚本，位于 `scripts/`。

| 操作 | Windows | macOS / Linux |
|------|---------|----------------|
| 一键启动前后端 | `scripts\start-all.bat` | `./scripts/start-all.sh` |
| 一键重启 | `scripts\restart-all.bat` | `./scripts/restart-all.sh` |
| 一键停止 | `scripts\stop-all.bat` | `./scripts/stop-all.sh` |
| 仅启动后端 | `scripts\start-api.bat` | `./scripts/start-api.sh` |
| 仅重启后端 | `scripts\restart-api.bat` | `./scripts/restart-api.sh` |
| 仅停止后端 | `scripts\stop-api.bat` | `./scripts/stop-api.sh` |
| 仅启动前端 | `scripts\start-web.bat` | `./scripts/start-web.sh` |
| 仅重启前端 | `scripts\restart-web.bat` | `./scripts/restart-web.sh` |
| 仅停止前端 | `scripts\stop-web.bat` | `./scripts/stop-web.sh` |

**说明：**

- 后端默认端口 **8000**，前端 **5173**（可用环境变量 `API_PORT` / `WEB_PORT` 覆盖，Linux 脚本）。
- Windows：后端/前端在独立 `cmd` 窗口中运行（窗口标题 `SK-API` / `SK-WEB`），停止脚本会按端口结束进程。
- Linux：后台 `nohup` 运行，PID 与日志在 `scripts/.run/`（`api.pid`、`web.pid`、`api.log`、`web.log`）。
- 后端优先使用 `apps/api/.venv`；若无 `.env` 会自动从 `.env.example` 复制。
- 前端若无 `node_modules` 会先执行 `npm install`。

**首次使用前仍需完成：** Python venv + `pip install`、Node `npm install`、MySQL、`.env` 配置（见上文各节）。


## 8. 功能与工具对应关系

| 能力 | 主要依赖 |
|------|----------|
| PDF 抽文本 / 样式 / 图 → DOCX | `pypdf`、`pdfplumber`、`python-docx`、`Pillow` |
| Markdown/HTML ↔ DOCX 等 | **系统 Pandoc** |
| 扫描件 OCR | Tesseract（+ 可选 Poppler `pdftoppm`） |
| 翻译 | 网络（Google API Key 或 MyMemory） |
| 支付开关 | `.env` 中 `PAYMENT_ENABLED` |
| 成长纪念册（`/growth-album`）Word 导出 | 前端 `docx`（纯浏览器本地生成，无需后端） |
| Windows 桌面 `.exe` 打包 | `electron` + `electron-builder`（`npm run build:exe`） |

---

## 9. 常见问题

**Q: pip 会安装 pandoc 吗？**  
A: 不会。必须单独安装系统 Pandoc，或配置 `PANDOC_PATH`。

**Q: Windows 报 WinError 2 / 找不到 pandoc？**  
A: 安装 Pandoc 并加入 PATH，或设置 `PANDOC_PATH` 后重启后端。

**Q: PDF 转 DOCX 没有截图？**  
A: 确认已安装 `Pillow`，并选择目标格式为 **docx**；日志中应有 `extracted N images`。

**Q: 日志在哪？**  
A: 默认 `{STORAGE_ROOT}/logs/sk-platform.log`，每天滚动保留约 30 天。

**Q: 只想用「成长纪念册」需要安装 Python 和 MySQL 吗？**  
A: 不需要。成长纪念册为纯前端模块，启动前端（`scripts\start-web.bat` 或直接运行打包后的 `.exe`）即可离线编辑并导出 Word（`.docx`）。
