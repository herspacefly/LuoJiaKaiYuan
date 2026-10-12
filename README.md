# 珞珈开源

中文校园代码协作学习平台 MVP。学生完成课程任务、编辑和提交真实 Git 仓库，教师与助教复核指定版本的作业，项目负责人主动发布校内作品。提供陪读、批改、诚信与规范四类助手及教学看板。

**评分规则：功能正确且满足题目限制，经教师或助教确认后记作业满分，默认 100 分。规范、格式、注释问题只作建议。AI 不发布成绩，首版不执行学生代码。**

## Windows 本地启动

需要 PowerShell 7.2+、Git、Node.js 22.12+（推荐 24）、Python 3.12+ 和 uv，并让 `git`、`node`、`npm`、`uv` 可以在终端调用。当前机器已具备这些工具。

在项目根目录运行：

```powershell
pwsh -File .\scripts\setup.ps1
pwsh -File .\scripts\start.ps1
pwsh -File .\scripts\seed.ps1
```

打开 [工作台](http://127.0.0.1:8000)、[本地 Gitea](http://127.0.0.1:3001) 或 [API 文档](http://127.0.0.1:8000/docs)。`setup.ps1` 安装锁定依赖、迁移数据库、生成接口类型并构建前端；`start.ps1` 启动两个后台服务并初始化管理员；`seed.ps1` 是独立的可重复示例初始化命令。日常使用只需 `start.ps1`。

Gitea 固定版本为 **28.1.0**，下载到 **`E:\Software_after2026\Gitea`** 并核验官方 SHA256。Playwright 浏览器位于 **`E:\Software_after2026\Playwright`**，下载缓存和临时目录位于 **`E:\Software_after2026\LuojiaDevCache`**，uv 如需下载 Python 则放在 **`E:\Software_after2026\Python`**。项目依赖保存在项目内的 `backend/.venv` 和 `frontend/node_modules`，应用数据保存在项目内的 `.data`；没有把 Gitea 下载到 C 盘。

管理员随机初始凭据保存在 `.data/admin-account.json`，登录后使用顶栏「修改密码」修改初始密码。Gitea 集成服务账号的凭据和令牌保存在 `.data`，平台数据库不保存用户密码。初次正式使用可以跳过 `seed.ps1`，由管理员创建实名账号。

| 演示角色 | 用户名 | 密码 |
| --- | --- | --- |
| 教师 | `teacher` | `Luojia!Demo2026` |
| 助教 | `assistant` | `Luojia!Demo2026` |
| 学生 | `student` / `student2` | `Luojia!Demo2026` |

示例包括「程序设计基础」、个人成绩统计作业、小组校园工具作业、两份真实 Git 提交及校内作品。示例相似代码用于演示复核线索，不代表真实学生的诚信判断。

停止与重启：

```powershell
pwsh -File .\scripts\stop.ps1
pwsh -File .\scripts\start.ps1
```

停止脚本校验可执行文件和进程开始时间，并处理 Windows 虚拟环境启动器的子进程。它只停止本项目拥有的服务。启动时若端口已有其他项目的服务，会明确报错。数据不会因停止服务而清除。默认只监听本机，正式校内网络部署是后续工作。

## 教学与协作流程

1. 管理员创建教师、助教和学生实名账号。教师创建课程，在课程详情按用户名添加成员，选择对应课程角色。
2. 教师发布作业，填写题目、示例、限制、允许语言、截止时间、满分和查重阈值。模板项目须属于本课程，发布时固定模板 SHA。已有提交后只可调整截止时间与阈值，修改题目请另发新作业。
3. 学生创建属于课程的项目，用网页上传或编辑 UTF-8 文件，也可使用 Git 客户端。个人作业使用本人独立仓库；小组作业邀请本课程成员协作，并通过任务、分支和合并请求记录进度。
4. 在作业页面选择项目与分支提交。平台解析并固定 40 位 commit SHA，重交产生新记录，后续修改不改变旧版本。后台自动做静态分析及同作业查重，模型配置后还会分析题目与代码逻辑。
5. 教师或助教查看固定版本、AI 参考依据、静态建议与相似片段，点击「确认达标，记满分」。未达标可退回修改，或说明功能／题目限制问题后记录人工成绩。所有复核均保留记录，看板统计最新提交。
6. 项目负责人在项目页面主动发布作品。所有平台登录用户可搜索、阅读该作品；课程私有作业与 AI 私有对话仍按成员关系授权。

AI 的结论是「建议达标／疑似未达标／无法判定」，不能直接成为最终成绩。没有实际运行，不能将解析通过解释为测试通过。小组提交率按覆盖的课程学生人数计算，待复核数按最新待复核提交计算。

## 实名账号与 CSV 导入

管理员「平台管理」支持创建账号、重置密码和 CSV 导入。UTF-8 CSV 列名如下，邮箱可留空，密码至少 8 个字符：

```csv
username,identity,name,role,email,password
student_demo,202610003,王同学,student,,ChangeMe!2026
teacher_demo,T2026002,李老师,teacher,,ChangeMe!2026
```

`role` 可为 `student`、`teacher`、`ta`、`admin`。每行独立处理并返回成功或失败，用户名与学号／工号必须唯一。账号与 Gitea 用户一对一绑定，Gitea 验证密码，平台签发 HttpOnly 会话；修改请求使用 CSRF 令牌。重置密码会注销该账号的所有平台会话。

权限同时检查账号角色和课程／项目成员关系：其他课程教师不能读取私有作业，助教只能给本课程添加学生，学生账号不能被直接提升为课程教师。课程教师可复核代码；对学生仓库的写入还需项目成员权限。管理员负责平台管理。

## 真实 Git 使用

在项目页面点击「Git 克隆」查看真实仓库地址。平台与 Git 使用相同用户名，客户端认证使用 Gitea 密码或个人访问令牌。首次输入由 Git 凭据管理器处理，避免将密码写入仓库地址。

```bash
git clone http://127.0.0.1:3001/student/score-summary.git
cd score-summary
git config user.name "你的姓名"
git config user.email "你的邮箱"
git switch -c feature/input-validation
# 修改文件后
git add .
git commit -m "处理输入边界条件"
git push -u origin feature/input-validation
```

回到项目页面选择「合并请求」，比较分支并合并。网页保存版本也产生真实 Git 提交，使用文件 blob SHA 防止覆盖已被他人修改的文件。网页提供 Monaco 编辑器、历史版本、单文件差异、任务负责人、成员和贡献记录。界面用中文解释版本、分支与合并请求。

Git 作者信息由客户端填写；平台操作人与签名 Webhook 中的实际 push 用户另行记录。作品发布只授予工作台阅读权限，底层 Gitea 仓库仍私有，Git 客户端访问需要仓库成员权限。Gitea 默认关闭注册和 SSH，使用本机 HTTP Git。

## AI 配置与四类助手

复制的 `.env` 来自 `.env.example`。填写兼容 OpenAI 的 `/chat/completions` 服务，`AI_BASE_URL` 应包括 `/v1`，不包含 `/chat/completions`：

```dotenv
AI_MODE=development
AI_BASE_URL=https://your-model-service.example/v1
AI_MODEL=your-model-name
AI_API_KEY=your-key
AI_TIMEOUT=90
```

保存后重启后端，管理员在「平台管理」检测模型连接。服务须支持普通 Chat Completions、SSE 流式响应和批改时的 JSON object 格式；无 API Key 的本地兼容服务可留空密钥。

交付校内模式示例：

```dotenv
AI_MODE=campus
AI_BASE_URL=http://model.campus.internal:8001/v1
AI_MODEL=campus-model
AI_API_KEY=
AI_CAMPUS_HOSTS=model.campus.internal
```

校内模式只连接明确允许的模型主机，关闭环境代理、不跟随重定向、没有云端回退。管理员应将允许列表填写为实际校内服务；名单本身不自动判断域名是否属于学校。开发模式会向配置的开发服务发送选定代码。

| 助手 | 操作与输出 |
| --- | --- |
| 陪读 | 项目内选择文件，用中文提问；SSE 实时回答，保存仅本人可见的对话历史。解释、错误分析和建议依据当前可访问文件。 |
| 批改 | 提交后自动分析，也可教师批量发起；Python、C/C++、Java、JS/TS 经 Tree-sitter 静态解析，再由配置模型分析题目、逻辑与限制，建议含文件与行号。 |
| 诚信 | 本课程、同作业最新提交之间，以规范化 token 与 Winnowing 指纹比较；保留原始行号和代码片段、提交版本演化记录，排除固定教师模板、依赖、生成文件及同项目组内提交。教师记录最终判断。 |
| 规范 | 从固定版本源代码生成 README 草稿，从两个固定版本的真实文件差异或编辑器内待提交的差异生成提交说明。编辑器内可预览生成的说明后保存一个新版本；README 草稿也需预览确认后写入。已存在的 Git 历史不会自动改写。 |

没有配置模型时明确显示不可用，静态分析、Git、人工复核和本地查重仍能工作。AI 超时或返回格式／源位置无效时，任务显示失败并支持重试，不写入成绩。任务存在 SQLite 中，重启将未完成的 running 任务重新排队。

分析上限：100 个源文件、总计 1.5MB、单文件 500KB；模型批改上下文超过 100,000 字符会返回无法判定。规范助手的差异上限是 50 个非生成文件、90,000 字符。查重使用 k=8、窗口=5 的规范化指纹包含度，取语言内最高相似度；变量和注释修改不影响规范化，短代码、跨语言改写和作者身份不能据此可靠判断。相似度只用于人工复核，不能证明抄袭或代写。

当前没有配置真实模型。测试已经覆盖兼容协议、超时、无效结构、SSE、校内地址限制与「AI 建议不发布成绩」；真实模型全流程验收待填写接口后进行。

## 测试与开发

服务启动并执行示例初始化后，运行完整验收：

```powershell
pwsh -File .\scripts\test.ps1 -NativeGit -Browser
```

无外部服务的后端验证与类型检查：

```powershell
pwsh -File .\scripts\test.ps1
```

后端使用 pytest，协议替身只存在于测试中。`-NativeGit` 创建两个临时真实 Gitea 账号，分别 clone、push、创建分支及合并请求，最后清理临时仓库和账号。`-Browser` 将 Chromium 下载到 E 盘指定目录，Playwright 验证真实工作台、复核与手机导航。浏览器测试会给示例作业增加人工复核记录，因此使用示例账号运行。类型检查和生产构建使用 `npm run typecheck`、`npm run build`。

开发模式：

```powershell
# 保持 Gitea 与后端运行，另一个终端执行
cd frontend
npm run dev
```

访问 `http://127.0.0.1:5173`，Vite 将 `/api/v1` 代理到后端。改动接口后，在 `backend` 运行 `.\.venv\Scripts\python.exe -m app.cli openapi`，在 `frontend` 运行 `npm run api:types`。账号、课程、作业、提交和看板输入输出类型由 OpenAPI 生成；Git 原生响应沿用 Gitea API 协议。

源码结构和验收证据见 [实现说明](docs/architecture.md)、[验收记录](docs/verification.md)。

## Linux 手动运行

业务代码、SQLite 和 Gitea API 保持跨平台；Windows `.ps1` 进程管理脚本使用 Windows CIM，Linux 使用下面的手动流程。Linux 部署未在当前 Windows 机器上执行验收。

先按 [Gitea 官方二进制安装说明](https://docs.gitea.com/installation/install-from-binary/) 安装相同版本的 Linux SQLite 二进制、Git、Python 3.12+、uv、Node.js。安装位置自行指定；以普通专用服务用户运行，编辑 `.env` 的 `GITEA_BINARY=/your/software/path/gitea`。

```bash
cp .env.example .env
# 修改 .env 的 GITEA_BINARY 为 Linux 二进制的绝对路径
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python -m app.cli gitea-config
cd ..
/your/software/path/gitea --work-path "$PWD/.data/gitea" --config "$PWD/.data/gitea/app.ini" web
```

保持 Gitea 终端运行，在另一个终端执行：

```bash
cd backend
uv run python -m app.cli gitea-token
uv run python -m app.cli init-admin
uv run python -m app.cli seed          # 可选示例
uv run python -m app.cli openapi
cd ../frontend
npm ci
npm run api:types
npm run build
cd ../backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

分别在终端 `Ctrl+C` 停止服务。后台队列目前按**单个 API 进程**运行，请保持 `--workers 1`。数据库相对路径按项目根目录解析。校内反向代理、HTTPS、域名、服务管理、网络权限与备份恢复演练需正式部署时配置，当前本地 Webhook 目标固定为 `127.0.0.1:8000`。

## 数据与故障排查

- `.data/luojia.db` 保存实名资料、课程、提交、成绩、任务与对话；`.data/gitea` 保存 Gitea SQLite 数据库、私有 Git 仓库和配置。仅备份平台 SQLite 不足以恢复源代码。
- 备份时先停止两个服务，再完整复制 `.data` 与 `.env` 到指定备份目录；恢复时停止服务再放回同一项目路径，启动前执行数据库迁移。跨路径恢复需修改 Gitea `app.ini` 中的绝对路径。生产备份与恢复演练属于后续部署工作。
- Git 连接失败检查 `.data/gitea.stderr.log` 和 `.data/gitea.stdout.log`；后端失败检查 `.data/api.stderr.log`。`/api/v1/health` 会分别报告 Git、模型配置及 SSO 状态。
- 未配置模型不是假 AI 回答；模型错误可在「助手任务」检查原因并重试。网络失败时页面有真实错误提示和重试入口。
- Gitea 28 的 Webhook 本机访问许可配置为 `[security] EGRESS_MODE = strict`、`ALLOWED_HOST_LIST = 127.0.0.1:8000`。本项目初始化脚本已设置，并使用 HMAC SHA256 验证 Git 事件。Gitea Actions 已关闭，首版不运行学生代码。
- 首次构建必须联网安装依赖；构建后的字体、Monaco 与资源从本机提供，不依赖公共 CDN。编辑器包较大，生产构建会提示大 chunk，项目页按需加载。

## 后续功能

1. 学生代码沙箱执行、资源限制、教师测试用例和运行结果评分。
2. 学校统一身份认证登录。当前仅有 `SchoolIdentityProvider` 适配协议和返回「尚未启用」的入口，`SSO_ENABLED` 不会自动启用未实现的认证。
3. 正式校内部署、HTTPS、学校网络访问策略、自动备份与恢复演练。
4. 规模扩大后的 PostgreSQL、独立多 worker 任务队列、分析并发和限流。
5. 更精细的结构相似度、版本连续性分析及有依据的诚信复核工具。首版不推断代写身份。

参考：[Gitea API 使用](https://docs.gitea.com/development/api-usage/)、[Winnowing 原论文](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf)。
