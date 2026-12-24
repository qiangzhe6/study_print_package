# 小学学习打印助手 V1.0

本目录包含正式开发说明书、数据库参考结构、原型和分阶段工程骨架。

## V1.1 优化进度

V1.1 已完成 P1–P6 的后端、管理端和小程序主流程骨架：数学应用题、语文词条/古诗课文、阅读理解父子结构、作文任务、英语练习、专属 PDF 渲染及已发布资料筛选。升级数据库时执行新增 Alembic 迁移 `20261217_001`；不要删除已有数据库或覆盖初始迁移。

新增主要接口：
- `GET /api/v1/mini/catalog`：目录筛选
- `GET /api/v1/mini/content`：已发布资料筛选
- `POST /api/v1/mini/math/word-problems/generate`：数学应用题生成
- `POST /api/v1/mini/print-jobs`：应用题打印任务
- `GET /api/v1/mini/reading/passages`：阅读文章列表
- `POST /api/v1/mini/reading/prints`：阅读 PDF
- `POST /api/v1/mini/writing/prints`：作文稿纸 PDF
- `GET /api/v1/mini/english/exercises`：英语练习列表
- `POST /api/v1/mini/english/prints`：英语练习 PDF
- `GET /api/v1/mini/print-jobs/{id}`：打印任务状态

数据库状态：Alembic 当前 head 为 `20261223_001`（在 `20261219_002` 基础上增加匿名用户追踪字段与访问记录表 `mini_user_visits`）。部署到服务器后需在项目根目录或 `backend` 目录之外执行 `alembic upgrade head`，避免 `backend/alembic` 目录遮蔽 Alembic 包名。

标准模板位于 `templates/v11/小学学习打印助手_V1.1_标准资料导入模板.xlsx`。

## 当前开发进度

后端已具备数据库模型与初始迁移、字典初始化、数学口算生成、语文和英语已发布资料抽取及 A4 PDF 生成，以及管理员登录和资料导入→暂存→审核→发布 API。管理后台现聚焦三个模块：数据总览（资料总数、注册用户、累计打印、今日访问、今日打印、7/30/90 天趋势、学科使用占比）、内容库管理（按学科/年级/册次/题型统计与筛选、查看/编辑/删除，默认数学一年级上册应用题、每页 10 条）、用户管理（用户、性别、年龄、地区、设备型号、访问次数、打印次数，支持排序、每页 10 人）。导入工作台暂不启用，但导入 API 保持可用。小程序端已接入数学口算、语文/英语资料练习与合成卷、匿名访问与打印统计，以及个人页可选的性别/年龄/地区资料；不采集姓名、手机号等个人身份信息。反馈运营、系统配置页面尚未实现；真实 PostgreSQL 集成测试和上线安全审查尚未完成，当前仍不能视为完整可上线产品。

## 目录

- `backend/` FastAPI 后端骨架
- `admin-web/` Vue 3 + Element Plus 管理后台
- `miniprogram/` 微信原生 TypeScript 小程序
- `templates/` 导入模板
- `docs/` 正式开发说明书
- `sql/schema.sql` PostgreSQL 参考结构

## 启动后端

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[test]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：`http://127.0.0.1:8000/health`

## 启动数据库

首次运行前在项目根目录复制 `.env.example` 为 `.env`，为本地数据库设置 `POSTGRES_PASSWORD`，并将 `DATABASE_URL` 中的密码设置为同一值。然后启动数据库：

```powershell
Copy-Item .env.example .env
# 编辑 .env 中的 POSTGRES_PASSWORD 与 DATABASE_URL

docker compose up -d db
```

管理员登录与导入 API 需要 PostgreSQL 已启动、迁移完成并初始化字典；未配置数据库时只可运行不依赖数据库的接口与测试。

## 启动管理后台

```powershell
cd admin-web
npm install
npm run dev
```

浏览器打开 `http://localhost:5173/`。默认连接 `http://127.0.0.1:8000` 后端；如需更改，可在 `admin-web/.env.local` 配置 `VITE_API_BASE_URL`。登录需要先启动后端、配置数据库、执行迁移和字典初始化，并创建管理员账号。管理端当前包含数据总览、内容库管理（统计矩阵、筛选、查看/编辑/删除）、用户管理（排序与分页）；资料导入流程暂不启用。生产部署时管理后台仅监听 `127.0.0.1:4173`，通过 SSH 隧道访问，不对公网暴露。

## 微信小程序

使用微信开发者工具导入 `miniprogram/`，并在项目设置中填写自己的测试/正式 AppID（不要提交 AppSecret）。目前已接通数学口算主流程，以及语文和英语资料练习流程：语文页可按年级、资料类型和数量读取已审核发布的资料；英语页可按年级选择单词、短语或句子资料。两者均支持预览和导出 A4 PDF，参考内容页可单独开关。没有已发布资料时会提示在管理后台导入授权资料，不会生成虚构语文或英语内容。

语文接口：`POST /api/v1/chinese/generate` 按年级、资料类型和数量抽取已发布内容；`POST /api/v1/chinese/prints` 按已发布资料 ID 生成练习 PDF。

英语接口：`POST /api/v1/english/generate` 按年级、资料类型（单词、短语、句子）和数量抽取已发布内容；`POST /api/v1/english/prints` 按已发布资料 ID 生成练习 PDF。语文、英语与数学 PDF 均使用受控下载接口 `GET /api/v1/prints/{id}`。

本地联调时先启动后端：

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

小程序 API 地址配置在 `miniprogram/utils/api.ts`，本机当前开发地址为 `http://192.168.3.29:8000`；电脑 IP 变化时需同步更新。后端监听 `0.0.0.0:8000`，真机联调时手机需与电脑处于同一 Wi-Fi，且 Windows 防火墙允许访问 8000 端口。开发者工具中可在本地调试阶段关闭“合法域名校验”；正式环境必须改用已备案的 HTTPS API 域名，并在微信公众平台配置 request / downloadFile 合法域名。PDF 接口依赖后端配置的中文字体，Windows 本机默认使用配置的中文字体路径。

## 管理员认证与资料导入

管理员登录通过数据库账号和 Argon2 密码哈希验证，JWT 使用环境变量密钥签发；导入、审核、发布接口按数据库角色权限逐次校验。导入中心支持 CSV/TSV、TXT、XLSX、DOCX、文本型 PDF；文件保存到私有存储目录，解析结果先进入待审核区。导入需要填写内容类型、来源说明和授权依据；只有所有行均审核通过后才可发布。

迁移并初始化字典后，可通过命令交互式创建首个管理员（密码不会作为命令行参数传递）：

```powershell
cd backend
python -m scripts.create_admin --username admin --role super_admin
```

生产环境必须配置至少 32 位的强随机 `ADMIN_JWT_SECRET`；生产模式使用默认或过短密钥时应用拒绝启动。不要创建或提交弱密码管理员。

后台接口：`POST /api/v1/admin/login`；`GET /api/v1/admin/overview?days=7|30|90`（数据总览）；`GET /api/v1/admin/content/stats`（内容库统计矩阵）；`GET /api/v1/admin/content`（列表，支持 `subject`、`content_type`、`grade`、`semester`、`keyword`、`status`、`page`、`page_size`）；`GET/PATCH/DELETE /api/v1/admin/content/{subject}/{content_type}/{item_id}`（查看/编辑/删除，编辑会校验来源标注并写入审计日志）；`GET /api/v1/admin/users`（用户列表，支持 `page`、`page_size`、`sort_by`、`sort_order`、`keyword`）。使用 Bearer token。资料导入接口保持可用：`GET/POST /api/v1/admin/imports`、`GET /api/v1/admin/imports/{id}`、`PATCH /api/v1/admin/imports/{id}/records/{record_id}`、`PATCH /api/v1/admin/imports/{id}/records/{record_id}/review`、`POST /api/v1/admin/imports/{id}/publish`。

小程序匿名追踪接口：`POST /api/v1/mini/users/visit`（上报访问并返回访问/打印次数）；`POST/GET /api/v1/mini/users/profile`（保存/读取可选的性别、年龄、地区、设备型号）。小程序通过 `X-Client-Id` 请求头上报稳定匿名标识，后端仅保存其 SHA-256 哈希。

## A4 PDF 生成

PDF 使用 ReportLab 服务端生成，默认 A4 纵向、可配置边距、姓名日期栏和独立答案页。接口：`POST /api/v1/prints`；受控下载：`GET /api/v1/prints/{id}`。中文字体必须在服务器本机合法安装，通过 `CHINESE_FONT_PATH` 环境变量或配置注入。

## 数学口算规则引擎

后端纯函数位于 `backend/app/services/math_engine.py`；可选 `seed` 可保证同一份生成记录稳定重放。确定性生成接口：`POST /api/v1/math/generate`。

## 数据库与迁移

```powershell
cd backend
.venv\Scripts\Activate.ps1
alembic upgrade head
python -m scripts.seed_dictionaries
```

首次迁移会创建全部参考表和基础字典；字典脚本可重复执行，不会创建默认管理员或弱密码。升级已有数据库时先备份，再执行 `alembic upgrade head`；Linux 服务器使用系统 Python 3.12 与系统级依赖运行后端（不使用 `.venv`），PostgreSQL 运行在 Docker 中且仅绑定本机。服务器上不要在 `backend` 目录内使用 `python -m alembic`（`backend/alembic` 会遮蔽 Alembic 包）；可在项目根目录执行 `cd /opt/study_print_package && PYTHONPATH=backend alembic -c backend/alembic.ini upgrade head`，然后用 `psql` 或接口确认 `alembic_version` 为 `20261223_001` 且 `mini_user_visits` 表存在。

## 测试

```powershell
cd backend
pytest

cd ..\admin-web
npm run test
npm run build
npm run lint
```

## 安全约束

- 不提交 `.env`、微信密钥、数据库密码和上传文件。
- V1.0 不接入大模型、支付、广告或会员。
- 公共资料发布前必须具备来源和授权依据。
