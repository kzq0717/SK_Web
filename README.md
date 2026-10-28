# SK Platform

智能文档平台（模块化）。已落地：

- **文件转换**（`sk-convert`）：多格式互转，PDF→DOCX 尽量保留截图与字体样式  
- **文档翻译**（`sk-translate`）：结构保留翻译，支持 Google / MyMemory / LibreTranslate  
- **题目练习**（`sk-quiz`）：数学加减法生成、入库、A4 打印（可扩展语文/英语）  

知识图谱与教材体系技术文档见：**[docs/TAXONOMY_KNOWLEDGE_GRAPH.md](docs/TAXONOMY_KNOWLEDGE_GRAPH.md)**
更完整的安装说明见：**[docs/INSTALL.md](docs/INSTALL.md)**  
生产环境发包与部署说明见：**[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React + TypeScript + Vite |
| 后端 | Python 3.10+ / FastAPI |
| 数据库 | MySQL |
| 反向代理 | Nginx（可选） |
| 存储 | `STORAGE_ROOT/yyyy/mm/dd/{recordId}/` |

---

## 目录结构

```
sk-platform/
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
│   └── web/                      # React 前端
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

→ **[docs/INSTALL.md](docs/INSTALL.md)**（含 pip 包说明、Windows/macOS/Linux 安装 Pandoc 等）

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
| `scripts\start-web.bat` / `restart-web.bat` | 仅前端 |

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

---

## 后续扩展

- 用户体系与鉴权  
- 真实支付（微信/支付宝）  
- 任务队列（Celery / ARQ）与监控  
