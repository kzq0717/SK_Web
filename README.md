# SK Platform

智能文档平台（模块化）。已落地：

- **文件转换**（`sk-convert`）：多格式互转，PDF→DOCX 尽量保留截图与字体样式
- **文档翻译**（`sk-translate`）：结构保留翻译，支持 Google / MyMemory / LibreTranslate
- **题目练习**（`sk-quiz`）：数学加减法生成、入库、A4 打印（可扩展语文/英语）
- **成长纪念册**（`growth-album`）：孩子成长纪念册在线编辑、多页实时预览、浏览器打印与标准 Word（`.docx`）导出，支持 A4 / B5 页面设置与一页多篇日记连续排版（纯前端本地存储，无需后端与数据库）

知识图谱与教材体系技术文档见：**[docs/TAXONOMY_KNOWLEDGE_GRAPH.md](docs/TAXONOMY_KNOWLEDGE_GRAPH.md)**
更完整的安装说明见：**[docs/INSTALL.md](docs/INSTALL.md)**  
生产环境发包与部署说明见：**[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React + TypeScript + Vite（含 `docx` 纯前端 Word 生成） |
| 桌面端（可选） | Electron + electron-builder（Windows 绿色免安装 `.exe` / 安装版 `.exe`） |
| 后端 | Python 3.10+ / FastAPI |
| 数据库 | MySQL |
| 反向代理 | Nginx（可选） |
| 存储 | `STORAGE_ROOT/yyyy/mm/dd/{recordId}/` |

---

## 目录结构

```
sk-platform/
├── .github/workflows/
│   └── build-windows-exe.yml     # GitHub Actions 云端自动构建 Windows .exe
├── apps/
│   ├── api/                      # FastAPI
│   │   ├── app/
│   │   │   ├── core/             # 配置、日志
│   │   │   ├── db/
│   │   │   ├── modules/
│   │   │   │   ├── convert/      # 文件转换
│   │   │   │   ├── translate/    # 文档翻译
│   │   │   │   └── quiz/         # 题目练习
│   │   │   └── main.py
│   │   ├── requirements.txt
│   │   └── .env.example
│   └── web/                      # React 前端 + Electron 桌面打包
│       ├── electron/             # Electron 主进程（含完整版与成长纪念册独立版入口）
│       ├── electron-builder.yml        # 完整版 Windows .exe 打包配置
│       ├── electron-builder.album.yml  # 成长纪念册独立版 Windows .exe 打包配置
│       ├── growth-album.html           # 成长纪念册独立打包 HTML 入口
│       ├── vite.album.config.ts        # 成长纪念册独立打包 Vite 配置（不依赖整站）
│       └── src/
│           ├── pages/
│           │   ├── ConvertPage.tsx
│           │   ├── TranslatePage.tsx
│           │   ├── QuizPage.tsx
│           │   └── GrowthAlbumPage.tsx   # 成长纪念册页面
│           ├── components/
│           │   └── growth-album/         # 第1页编辑、日记管理、A4/B5页面设置、纸张预览
│           ├── types/album.ts
│           └── utils/
│               ├── albumLogic.ts         # 排版分页与本地存储
│               └── docxGenerator.ts      # 仿宋 Word (.docx) 导出引擎
├── scripts/                      # 启动 / 停止 / 重启脚本
│   ├── start-all.bat|.sh
│   ├── restart-all.bat|.sh
│   ├── start-api / stop-api / restart-api
│   └── start-web / stop-web / restart-web
├── docs/
│   └── INSTALL.md
├── nginx/
└── README.md
```

---

## 快速开始

### 1. 安装文档（推荐先读）

→ **[docs/INSTALL.md](docs/INSTALL.md)**（含 pip 包说明、Windows/macOS/Linux 安装 Pandoc、前端与 Windows `.exe` 打包说明）

### 2. 一键启动（推荐）

完成依赖安装后，可用脚本启动/重启：

**Windows（双击或在 `scripts` 目录执行）：**

| 脚本 | 作用 |
|------|------|
| `scripts\build-release.bat` | 一键打包生产发布包（隐藏源码/压缩归档） |
| `scripts\start-all.bat` | 一键启动后端 + 前端 |
| `scripts\restart-all.bat` | 一键重启 |
| `scripts\stop-all.bat` | 一键停止 |
| `scripts\start-api.bat` / `restart-api.bat` | 仅后端 |
| `scripts\start-web.bat` / `restart-web.bat` | 仅前端（若仅使用「成长纪念册」，只启动前端即可） |

**macOS / Linux：**

```bash
chmod +x scripts/*.sh
./scripts/build-release.sh # 一键打包生产发布包（隐藏源码/压缩归档）
./scripts/start-all.sh      # 一键启动
./scripts/restart-all.sh    # 一键重启
./scripts/stop-all.sh       # 一键停止
./scripts/restart-api.sh    # 仅重启后端
./scripts/restart-web.sh    # 仅重启前端
```

- 前端：http://localhost:5173
- 成长纪念册直达地址：http://localhost:5173/growth-album
- API 文档：http://localhost:8000/docs
- 后端日志（Linux 脚本）：`scripts/.run/api.log`
- 业务日志：`apps/api/storage/logs/sk-platform.log`（按日滚动）

### 3. 手动启动（可选）

**后端：**

```bash
cd apps/api
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**前端：**

```bash
cd apps/web
npm install
npm run dev
```

---

## 打包为 Windows 可执行程序（`.exe`，双击直接运行）

前端工程已内置 Electron 桌面封装，可将「成长纪念册」及前端界面打包为**独立 Windows 64 位 `.exe` 程序**，拷贝到未安装 Node.js / Python 的 Windows 10/11 电脑上直接双击运行（数据本地持久化在电脑用户目录中）。

### 方式一：本地命令行一键打包

#### A. 仅打包「孩子成长纪念册」独立版（推荐，不依赖整套工程）

只打包成长纪念册模块（输出 `dist-album/`，不包含其他业务页面、顶部导航栏或后端依赖）：

```bash
cd apps/web
npm install
npm run build:album                # 仅构建成长纪念册静态包 → apps/web/dist-album/
npm run build:album:exe            # 生成独立绿色单文件版 → apps/web/release-album/GrowthAlbum-Standalone-Windows-Portable-0.1.0.exe
# 或生成独立向导安装版：
npm run build:album:exe:installer  # 生成独立安装程序 → apps/web/release-album/GrowthAlbum-Standalone-Windows-Setup-0.1.0.exe
```

#### B. 打包 SK Platform 完整版前端

```bash
cd apps/web
npm install
npm run build:exe            # 生成绿色单文件免安装版：apps/web/release/SK-GrowthAlbum-Windows-Portable-0.1.0.exe
# 或生成向导安装版：
npm run build:exe:installer  # 生成安装程序：apps/web/release/SK-GrowthAlbum-Windows-Setup-0.1.0.exe
```

### 方式二：GitHub Actions 云端自动构建与发布 Release 包

仓库已配置 [.github/workflows/build-windows-exe.yml](.github/workflows/build-windows-exe.yml)，支持选择打包 **成长纪念册独立版（`standalone`）**、**SK Platform 完整版（`full`）** 或 **两者都打包（`both`）**，同时支持产出前后端生产发布包（`SK_Web_release_*.zip`）：

1. **自动生成 GitHub Release（推荐）**：推送 `v*` 标签（如 `git tag v0.1.0 && git push origin v0.1.0`），或在 **Actions** → **Build Windows EXE & Release** → **Run workflow** 中勾选 **publish_release** 并填写 `release_tag`，构建完成后会自动创建 GitHub Release 并挂载独立版 `.exe`、完整版 `.exe` 与 `.zip` 安装包。
2. **仅构建临时下载包**：直接点击 **Run workflow**（可在 `exe_target` 中选 `standalone` 仅构建成长纪念册独立版），构建完成后在运行详情页底部的 **Artifacts** 下载 `GrowthAlbum-Standalone-Windows-EXE`（独立版）、`SK-GrowthAlbum-Windows-EXE`（完整版）或 `SK-Web-Full-Release-ZIP`。

> **说明**：独立版 `.exe` 仅包含「孩子成长纪念册」，无整站顶部导航与其余页面，可纯离线编辑、手写线打印并导出 Word（`.docx`）；完整版 `.exe` 默认打开 `/growth-album`，若本地同时启动了后端 `apps/api`（端口 `8000`），会自动将 `/api` 请求转发至本地后端。

---

## Python 依赖一览（pip）

详见 `apps/api/requirements.txt`：

| 包 | 作用 |
|----|------|
| fastapi / uvicorn | API 服务 |
| sqlalchemy / pymysql | 数据库 |
| pypdf / pdfplumber | PDF 文本、样式、图片 |
| python-docx / Pillow | 生成 DOCX、嵌入截图 |
| pydantic-settings | 配置 |

系统级工具（**非 pip**）：

| 工具 | 作用 | 必须？ |
|------|------|--------|
| **Pandoc** | MD/HTML↔DOCX 等 | 推荐 |
| Poppler | pdftotext 等 | 可选 |
| Tesseract | 扫描件 OCR | 扫描件需要 |

Pandoc 安装摘要：

| 系统 | 命令 / 方式 |
|------|-------------|
| Windows | [安装包](https://pandoc.org/installing.html) 或 `winget install JohnMacFarlane.Pandoc`；可设 `PANDOC_PATH` |
| macOS | `brew install pandoc` |
| Ubuntu/Debian | `sudo apt install pandoc` |

完整步骤与排错见 [docs/INSTALL.md](docs/INSTALL.md)。

---

## 配置要点（`.env`）

```bash
PAYMENT_ENABLED=false          # false=调试跳过支付
PANDOC_PATH=                   # Windows 可填 pandoc.exe 全路径
TRANSLATE_PROVIDER=auto
GOOGLE_TRANSLATE_API_KEY=
STORAGE_ROOT=./storage
```

---

## 模块说明

### 文件转换 `/api/convert`

上传 →（可选支付）→ 转换 → 下载。  
PDF→DOCX：抽取内嵌图 + 字符级字号/粗体/对齐近似还原。

### 文档翻译 `/api/translate`

上传 → 选择语言 → 结构保留翻译 → 下载。

### 题目练习 `/quiz`

数学加减法出题、入库与 A4 打印。

### 成长纪念册 `/growth-album`

纯前端实时排版与标准 Word（`.docx`）导出（无需启动 Python 后端或 MySQL）：

- **全局字体**：全文统一锁定为 **仿宋**（含正文字体、西文/东亚字体及默认样式）。
- **第 1 页（三部分）**：
  1. **个人生活照**：支持本地上传生活照或保留虚线照片粘贴框。
  2. **自我介绍**：四号字（14pt），底部带手写横线，支持输入内容或一键切换空白手写线打印。
  3. **家长寄语**：四号字（14pt），底部带手写横线，支持落款右对齐。
- **第 2 页起（成长日记）**：
  - 日记题目：**居中、三号字（16pt）**、仿宋。
  - 小题目：**居中、四号字（14pt）**、仿宋。
  - 正文：**小四号字（12pt）、1.5 倍行距、首行缩进 2 个字符、两端对齐**、仿宋。
  - 排版模式：默认**一页多篇连续排版**（自动分页并在篇间保留合理间距），也可在「页面设置」中切换为「每篇日记独立分页」。
- **页面设置**：支持 **A4（210×297 mm）**、**B5 ISO（176×250 mm）**、**B5 JIS（182×257 mm）** 纸张尺寸与页边距，实时预览、浏览器打印（`@page`）与导出的 `.docx` 保持严格一致。

---

## 后续扩展

- 用户体系与鉴权
- 真实支付（微信/支付宝）
- 任务队列（Celery / ARQ）与监控
