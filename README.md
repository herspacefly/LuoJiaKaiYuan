# 珞珈开源

中文校园代码协作学习平台 MVP。学生完成课程任务、编辑和提交真实 Git 仓库，教师与助教复核指定版本的作业，学生在每份作业的独立私有工作区完成任务，负责人主动发布独立开源作品。访客可阅读、clone 和下载已公开项目。提供陪读、批改、诚信与规范四类助手及教学看板。

**评分规则：功能正确且满足题目限制，经教师或助教确认后记作业满分，默认 100 分。规范、格式、注释问题只作建议。AI 不发布成绩，首版不执行学生代码。**

## Windows 本地启动

需要 PowerShell 7.2+、Git、Node.js 22.12+（推荐 24）、Python 3.12+ 和 uv，并让 `git`、`node`、`npm`、`uv` 可以在终端调用。当前机器已具备这些工具。

在项目根目录运行：

```powershell
pwsh -File .\scripts\setup.ps1
pwsh -File .\scripts\start.ps1
pwsh -File .\scripts\seed.ps1
```

打开 [工作台](http://127.0.0.1:8000)、[本地 Gitea](http://127.0.0.1:3001) 或 [API 文档](http://127.0.0.1:8000/docs)。`setup.ps1` 安装锁定依赖、迁移数据库、生成接口类型并构建前端；`start.ps1` 校验数据库版本、启动两个后台服务、初始化管理员并登记旧作业工作区；`seed.ps1` 是独立的可重复示例初始化命令。

**日常使用直接双击项目根目录的 `启动珞珈开源.cmd`**。它自动启动 Gitea 与网站，检查 Git 连接、登录页面、前端资源和会话接口，成功后打开默认浏览器的 [登录页](http://127.0.0.1:8000/login)。已有登录会话会直接进入工作台。重复或同时点击会复用服务；关闭启动窗口不会停止网站。失败时窗口保留错误，并记录到 `.data/launch.log`，修复后可重新双击。

双击入口使用已有的 PowerShell 7.2+，依次查找 `E:\Software_after2026\PowerShell`、PATH、系统 PowerShell 7 和当前机器已有的 Codex runtime；Git 不在 PATH 时使用 `E:\Software_after2026\Git`，并补齐 Git Bash 路径以支持提交钩子。它不下载工具、不重复初始化演示数据，也不保存或代填用户密码。安装到新机器仍需先完成上面的 `setup.ps1`。终端启动仍可使用 `start.ps1`；验收时可运行 `.\启动珞珈开源.cmd -NoBrowser` 跳过打开浏览器。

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

## 课程作业与开源平台

「我的课程」显示课程卡片，侧栏同时列出课程。点击课程只查看该课程的作业、截止时间、提交状态、成绩和反馈。教师和助教从独立的「教学管理」入口管理成员、发布作业和查看统计。

1. 管理员创建实名账号，教师创建课程并添加成员，在教学管理中发布作业；需要公共模板时，可在同一入口创建和编辑私有教师模板。
2. 学生打开作业，点击「开始作业」。系统通过持久化任务初始化本作业的独立私有 Git 工作区，无需在开源平台创建项目。可新建、编辑和上传文件，保存版本；个人作业不允许添加协作者，小组负责人可邀请本课程成员，使用分支、任务及合并请求协作。
3. 从作业页面选择本作业工作区的分支提交。平台固定完整 commit SHA，历史版本、反馈和成绩集中保留。其他作业工作区及旧共享仓库不能直接用于新的提交。
4. AI 与静态分析提供参考，教师或助教复核功能和限制，确认达标即记录作业满分。AI 不记成绩，规范、格式和注释只作建议。没有运行学生代码，解析通过不等于运行测试通过。
5. 在任意有权发布的提交记录点击「发布到开源平台」。个人作业由本人确认，小组由负责人确认，无教师审批或成绩门槛。填写独立名称、仓库标识、简介、分类和标签。
6. 发布任务复制**选定提交的完整 Git 文件树**，创建一个只有根提交的新仓库。二进制和文件模式保留，课程成绩、反馈、AI 对话及其他分支历史不会复制。显示进度、真实错误及重试；同名已有原生仓库不会被接管。
7. 新开源仓库与课程仓库独立：课程重交不会更新作品，作品之后的编辑不会改变旧提交与成绩。

网页文本编辑上限为 500KB，文件上传支持文本和二进制，单文件上限 5MB；更大文件使用 Git 客户端或 Release 附件。已提交版本只读，保存文件时通过 blob SHA 检查并发冲突。小组提交率按覆盖的课程学生人数计算，看板和查重使用个人或小组的最新有效提交。

「开源平台」提供发现项目、我的仓库和我的收藏，整合竞赛、社团、校园工具与作业成果分类。仓库首页展示所有者、公开状态、文件列表和 README；代码、Issue、合并请求、讨论、自动化、发布和设置使用中文导航。公开主页仅包含主动填写的公开资料和已发布项目。

- 自主项目和 Fork 初始私有，负责人从设置中主动发布后允许访客浏览、clone、下载。创建、Star、Fork、讨论和写入需要实名登录；写入仍要求负责人或协作者权限。公开平台响应不包含学号、课程成员和成绩字段。
- Star 使用 Gitea 官方接口。**当前 Gitea 的原生 Fork 会强制继承上游可见性，无法单独改私有**。为满足默认私有，平台使用 Gitea 官方 `/repos/migrate` 接口创建保留 Git 历史的独立派生仓库，SQLite 保存上游关联。可在派生仓库内分支协作并单独发布；原生跨仓库合并请求留待后续适配。该限制经过实际 API 和匿名 Git 验证，也见 [Gitea 上游实现](https://github.com/go-gitea/gitea/blob/main/routers/api/v1/repo/repo.go)。
- Release 支持固定提交的版本标签、说明、草稿、正式发布、附件上传和下载，附件上限 **100MB**。未发布的版本草稿不向普通访客展示，私有仓库附件也需相应权限。
- 讨论提供交流、问题、想法和公告分类，可回复、编辑本人内容、采纳问题答案；负责人和管理员可管理、锁定讨论。
- 自动化提供模板、YAML 编辑和语法／基础结构校验，YAML 保存到 Git，启停状态存于 SQLite。通过 Git push、快照发布或 Fork 带入的流程文件也可管理，初始配置为停用。全局 Gitea Actions 关闭、没有执行器；界面显示「尚未接入执行器」，运行按钮禁用，API 返回 503，没有模拟成功记录。

## 旧数据迁移与备份

升级已有安装时运行：

```powershell
pwsh -File .\scripts\migrate.ps1
```

脚本停止本项目服务，完整备份平台数据库、Gitea 数据库、Git 仓库、附件、配置和本地凭据到项目 `.backups/<时间戳>`，再执行 Alembic 迁移并启动。`setup.ps1` 和 `start.ps1` 在检测到旧数据库版本时也会先备份；旧服务还在运行时会提示使用迁移脚本。仅需备份可使用 `scripts/backup.ps1`，完成后服务保持停止。

迁移将原有课程仓库标记为 `coursework`，独立项目标记为 `open`。按每份作业、个人或小组最新提交的 SHA 初始化不同工作区，同一旧仓库用于多份作业也会分开。旧提交编号、SHA、成绩、反馈和复核不修改；旧仓库及分支保留。工作区可将有权限的课程旧版本导入新的 `import-<任务编号>` 分支，不覆盖当前分支。旧页面链接按仓库用途跳转。

仓库编号不复用，已删除项目的历史任务不会指向新仓库。仓库目的及权限在服务器检查，开源搜索、列表、公开主页和开源仓库统计都排除课程仓库。发布状态同步到 Gitea 的真实 private 标记，关闭全站浏览必须登录的限制，但继续禁止自主注册。

恢复时停止服务，用指定备份恢复平台数据库、Gitea 目录及凭据，并在同一项目路径启动；跨路径恢复须更新 `app.ini` 的绝对路径。备份包含私有数据与凭据，应按本地部署权限保管。正式校内备份策略和恢复演练仍是后续工作。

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

在课程工作区点击「Git 克隆」，或在开源仓库首页复制 clone 命令，使用界面显示的实际地址（下面的编号仅为示例）。平台与 Git 使用相同用户名，客户端认证使用 Gitea 密码或个人访问令牌。首次输入由 Git 凭据管理器处理，避免将密码写入仓库地址。

```bash
git clone http://127.0.0.1:3001/student/coursework-a1-u4.git
cd coursework-a1-u4
git config user.name "你的姓名"
git config user.email "你的邮箱"
git switch -c feature/input-validation
# 修改文件后
git add .
git commit -m "处理输入边界条件"
git push -u origin feature/input-validation
```

回到项目页面选择「合并请求」，比较分支并合并。网页保存版本也产生真实 Git 提交，使用文件 blob SHA 防止覆盖已被他人修改的文件。网页提供 Monaco 编辑器、历史版本、单文件差异、任务负责人、成员和贡献记录。界面用中文解释版本、分支与合并请求。

Git 作者信息由客户端填写；平台操作人与签名 Webhook 中的实际 push 用户另行记录。已发布开源仓库在 Gitea 中真正公开，支持匿名 clone；课程工作区和未发布仓库始终私有，客户端需要相应成员的凭据。Gitea 默认关闭注册和 SSH，使用本机 HTTP Git。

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

后端使用 pytest，协议替身只存在于测试中。`-NativeGit` 使用多组临时真实 Gitea 账号与隔离平台数据库，分别 clone、push、创建分支及合并请求，最后清理临时仓库和账号。`-Browser` 将 Chromium 下载到 E 盘指定目录，Playwright 验证课程导航、真实工作区、复核、访客手机阅读、指定版本发布、讨论、工作流和 Release。发布验收的临时仓库会清理。浏览器测试会给示例作业增加人工复核记录，因此使用示例账号运行。类型检查和生产构建使用 `npm run typecheck`、`npm run build`。

开发模式：

```powershell
# 保持 Gitea 与后端运行，另一个终端执行
cd frontend
npm run dev
```

访问 `http://127.0.0.1:5173`，Vite 将 `/api/v1` 代理到后端。改动接口后，在 `backend` 运行 `.\.venv\Scripts\python.exe -m app.cli openapi`，在 `frontend` 运行 `npm run api:types`。账号、课程、作业、提交和看板输入输出类型由 OpenAPI 生成；Git 原生响应沿用 Gitea API 协议。

源码结构和验收证据见 [实现说明](docs/architecture.md)、[验收记录](docs/verification.md)。

真实重启验收（已初始化演示账号时）：在 `backend` 运行 `.\.venv\Scripts\python.exe tests/probe_restart.py`。它创建临时私有仓库、讨论、流程与附件，停止并重启实际服务，校验状态后清理临时仓库。

双击启动与真实登录专项验收（Windows、已初始化演示账号；会重启本项目服务）：

```powershell
cd frontend
$env:RUN_WINDOWS_LAUNCH = '1'
npm run test:e2e -- e2e/launch.spec.ts
Remove-Item Env:RUN_WINDOWS_LAUNCH
```

该检查从实际 `.cmd` 入口冷启动，模拟没有开发终端 PATH 的双击环境，验证重复及同时点击不增加服务进程、Git 单独停止后的自动恢复、完整重启后的会话保留，并以学生和教师账号在真实浏览器中登录、刷新、退出，确认错误密码被拒绝。普通 Playwright 测试默认跳过此项，避免意外停止服务。启动脚本本身检查服务和登录入口就绪，账号凭据登录验证在验收中执行。

## Linux 手动运行

业务代码、SQLite 和 Gitea API 保持跨平台；Windows `.ps1` 进程管理脚本使用 Windows CIM，Linux 使用下面的手动流程。Linux 部署未在当前 Windows 机器上执行验收。

先按 [Gitea 官方二进制安装说明](https://docs.gitea.com/installation/install-from-binary/) 安装相同版本的 Linux SQLite 二进制、Git、Python 3.12+、uv、Node.js。安装位置自行指定；以普通专用服务用户运行，编辑 `.env` 的 `GITEA_BINARY=/your/software/path/gitea`。

```bash
cp .env.example .env
# 修改 .env 的 GITEA_BINARY 为 Linux 二进制的绝对路径
cd backend
uv sync --locked
uv run python -m app.cli prepare-db
uv run python -m app.cli gitea-config
cd ..
/your/software/path/gitea --work-path "$PWD/.data/gitea" --config "$PWD/.data/gitea/app.ini" web
```

保持 Gitea 终端运行，在另一个终端执行：

```bash
cd backend
uv run python -m app.cli gitea-token
uv run python -m app.cli init-admin
uv run python -m app.cli migrate-workspaces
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

- `.data/luojia.db` 保存实名资料、课程、提交、成绩、任务与对话；`.data/gitea` 保存 Gitea SQLite 数据库、Git 仓库、Release 附件和配置。仅备份平台 SQLite 不足以恢复源代码。
- 使用 `scripts/backup.ps1` 或 `scripts/migrate.ps1` 做停止服务后的完整备份；保留 `.backups` 与工作区旧仓库，直到确认升级正常。
- Git 连接失败检查 `.data/gitea.stderr.log` 和 `.data/gitea.stdout.log`；后端失败检查 `.data/api.stderr.log`。`/api/v1/health` 会分别报告 Git、模型配置及 SSO 状态。
- 未配置模型不是假 AI 回答；模型错误可在「助手任务」检查原因并重试。网络失败时页面有真实错误提示和重试入口。
- Gitea 28 的 Webhook 本机访问许可配置为 `[security] EGRESS_MODE = strict`、`ALLOWED_HOST_LIST = 127.0.0.1:8000`。本项目初始化脚本已设置，并使用 HMAC SHA256 验证 Git 事件。Gitea 仓库迁移仅允许 `[migrations] EGRESS_MODE = strict`、`ALLOWED_HOST_LIST = 127.0.0.1:3001`，用于同机派生；不会开放任意导入地址。Gitea Actions 已关闭，本轮不运行学生代码或流程。
- 首次构建必须联网安装依赖；构建后的字体、Monaco 与资源从本机提供，不依赖公共 CDN。编辑器包较大，生产构建会提示大 chunk，项目页按需加载。

## 后续功能

1. 学生代码沙箱执行、资源限制、教师测试用例和运行结果评分。
2. 学校统一身份认证登录。当前仅有 `SchoolIdentityProvider` 适配协议和返回「尚未启用」的入口，`SSO_ENABLED` 不会自动启用未实现的认证。
3. 正式校内部署、HTTPS、学校网络访问策略、自动备份与恢复演练。
4. 规模扩大后的 PostgreSQL、独立多 worker 任务队列、分析并发和限流。
5. CI 执行器、原生跨仓库合并请求与 Git LFS 资产的专门迁移适配。
6. 更精细的结构相似度、版本连续性分析及有依据的诚信复核工具。首版不推断代写身份。

参考：[Gitea API 使用](https://docs.gitea.com/development/api-usage/)、[Winnowing 原论文](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf)。
