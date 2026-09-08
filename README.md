# SK Platform

智能文档平台（模块化起步版）。当前已落地 **文件转换（sk-convert）** 模块。

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | React 19 + TypeScript + Vite |
| 后端 | Python 3.12 + FastAPI |
| 数据库 | MySQL |
| 反向代理 | Nginx |
| 文件存储 | 本地目录 `yyyy/mm/dd/{recordId}/` |

## 目录结构

```
sk-platform/
├── apps/
│   ├── api/                 # FastAPI 后端
│   │   ├── app/
│   │   │   ├── core/        # 配置
│   │   │   ├── db/          # 数据库会话
│   │   │   ├── modules/
│   │   │   │   └── convert/ # 文件转换模块
│   │   │   ├── tasks/
│   │   │   └── main.py
│   │   ├── requirements.txt
│   │   └── .env.example
│   └── web/                 # React 前端
│       ├── src/
│       │   ├── pages/ConvertPage.tsx
│       │   ├── components/
│       │   └── api/
│       └── package.json
├── nginx/sk.conf
├── docker/
└── scripts/
```

## 快速启动（开发）

### 1. 数据库

创建 MySQL 数据库与用户：

```sql
CREATE DATABASE sk_platform DEFAULT CHARACTER SET utf8mb4;
CREATE USER 'sk'@'%' IDENTIFIED BY 'sk_password';
GRANT ALL ON sk_platform.* TO 'sk'@'%';
FLUSH PRIVILEGES;
```

### 2. 后端

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # 按需修改数据库与 STORAGE_ROOT
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 前端

```bash
cd apps/web
npm install
npm run dev
```

浏览器访问：http://localhost:5173  
API 文档：http://localhost:8000/docs

### 4. Nginx（可选，生产）

将 `nginx/sk.conf` 放入站点配置，前端执行 `npm run build` 后把 `dist` 部署到 `/var/www/sk-web/dist`。

## 转换流程

1. 用户上传文件 → `POST /api/convert/upload`  
   - 按 `yyyy/mm/dd/{recordId}/` 落盘  
   - PDF 使用 pypdf/pdfinfo 精确计页，其他格式按大小估算  
   - 写入 `convert_records` 表，状态 `pending`  
2. 支付（当前为模拟接口）→ `POST /api/convert/pay`  
   - 状态改为 `paid`，触发后台转换任务  
3. **真实转换任务**（`app/modules/convert/converter.py`）  
   - **PDF 版式保留**：优先 `pdftohtml -c -s` 生成带定位的 HTML，并用 `pdfplumber` 提取表格  
   - 其他格式：源文件 → Markdown → 目标格式（pandoc）  
   - PDF 输出优先使用 `lualatex` / `xelatex` / `pdflatex`  
   - 状态 `processing` → `success` / `failed`  
4. 轮询 `GET /api/convert/status/{record_id}`  
5. 下载 `GET /api/convert/download/{record_id}`

**依赖的系统工具**：`pandoc`、`pdftotext`、`pdfinfo`、`pdftohtml`（可选 `lualatex`/`pdflatex` 以支持 PDF 输出）。

生产环境建议将转换任务迁移至 Celery / ARQ，并接入真实支付回调。

## 翻译模块

- 路由前缀：`/api/translate`
- 版式保留：HTML 文本节点翻译后回写 DOCX/HTML/MD/PDF
- 引擎配置（`apps/api/.env`）：

```bash
TRANSLATE_PROVIDER=auto          # auto | google | mymemory
GOOGLE_TRANSLATE_API_KEY=你的密钥  # Google Cloud Translation API v2
```

- `auto`：配置了 `GOOGLE_TRANSLATE_API_KEY` 时优先使用 Google，失败时回退 MyMemory  
- 申请密钥：Google Cloud Console → 启用 Cloud Translation API → 创建 API Key  

## 后续扩展

- 用户体系与鉴权
- 真实支付（微信/支付宝）
- 任务队列与监控
