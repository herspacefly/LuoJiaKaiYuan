# 同站启用和回退

聊天由平台同一 HTTPS 站点提供 `/chat/`、侧栏页面 `/chat/panel/` 和 `/platform/api/v1/chat/`。默认路由返回 404。启用后，带有站内助手组件的页面显示右下角入口，普通账号和管理员使用各自的 OAuth 授权。侧栏需要 Gitea 共用页面和自定义资源与聊天服务同步部署。

1. 在 Gitea 站点管理 `/-/admin/applications` 注册专用 confidential OAuth 应用，精确回调为 `https://<站点>/chat/oauth/callback`，保留二次授权。创建页的客户端密钥写入服务环境文件。保持 C03 的应用和配置独立。聊天请求 `write:user write:repository write:organization write:notification`。Gitea 28.3.0 的普通账号 OAuth 实测中，使用 `read:user write:repository` 调用建库返回 403，增加 `write:user` 授权后建库返回 201。
2. 在 Linux 平台主机准备专用 `luojia-chat` 服务用户与组，以及 root 所有、权限为 0600 的 `/etc/luojia-chat/service.env`。按 [配置示例](../config.env.example) 填写站点、OAuth、数据库、加密密钥和模型提供方预设。用服务主机经实际出站路径验证同一个 HTTPS 站点及其 CA。使用私有 CA 时将核对过的公开根证书路径填入 `CHAT_CA_FILE`。证书可放在 `root:luojia-chat`、权限为 0750 的配置目录中，启动前用 `runuser -u luojia-chat -- test -r <证书路径>` 检查服务用户可读。另核实服务用户可以通过内部地址连接现有 `integration` 数据库及独立角色，保留 PostgreSQL 内网配置。
3. 使用 Python 3.12 建立服务虚拟环境，按 [C03 requirements.lock](../../c03/requirements.lock) 安装锁定依赖。解释器、虚拟环境和源码需位于服务用户可读取且 `ProtectHome=true` 仍可访问的位置。安装本目录三个 systemd 单元，按实际安装位置调整单元路径，然后启动 `luojia-chat.service` 和 `luojia-chat-purge.timer`。服务启动时迁移聊天表，然后在 `/run/luojia-chat/chat.sock` 接收代理请求。为 Caddy 配置访问这个套接字的组权限。
4. 在同一个 HTTPS 站点加入 [Caddy 配置](../../../../infra/platform/Caddyfile) 的聊天路由，保留实际 Gitea 上游、证书设置和其他路由。使用原生 Caddy 时，在站点进程环境设置 `LUOJIA_CHAT_ENABLED=true` 后验证并加载配置。原生 Caddy 的服务账号须能访问 `luojia-chat` 组的套接字。把聊天入口相关模板改动合入现有 Gitea custom 树，再按实际服务的模板加载方式应用。

Linux Compose 部署可使用 [opt-in overlay](../../../../infra/platform/chat.compose.yaml)。它仅给 Caddy 增加套接字只读挂载、访问组和路由开关。复用现役 Compose 项目名、环境文件、主配置和所有在用的覆盖文件。设置 `CHAT_PROXY_GID` 为主机 `luojia-chat` 组的数字 GID。以下 Bash 示例中的 `compose` 数组应按现役实例填入覆盖文件及路径。

```sh
compose=(docker compose --project-name "<现役项目名>" --env-file "<现役环境文件>" -f "<现役主配置>")
"${compose[@]}" -f "<chat.compose.yaml>" config --quiet
"${compose[@]}" -f "<chat.compose.yaml>" up -d --no-deps --force-recreate --pull never caddy
```

检查原站点、`/chat/healthz` 和各页面入口，再分别用普通账号和管理员完成 OAuth，验证侧栏、原页返回、账号切换及一轮聊天。服务使用同站 HTTPS 和精确回调地址，代理配置应避免记录回调查询参数。生产数据库和公共服务的启用由平台维护者在已授权窗口执行。

升级后应通过同站代理验证 `POST /platform/api/v1/chat/turns/stream` 返回 `text/event-stream`，并用浏览器确认首段文字在最终回执前显示。沿用当前 Caddy 反代，保持 SSE 响应的事件逐段送达。数据库迁移是增量变更。需要回退版本时，恢复上一个聊天服务的 systemd 单元和源码路径，保留新增表和旧有数据。

回退时移除开关，或用上述命令重建 Caddy 时仅省略 `-f "<chat.compose.yaml>"`。核对传统站点可达、聊天路由返回 404、AI 助手入口消失。路由回退保留数据卷和聊天表。若需停用聊天进程，先停止清理计时器，再停止聊天服务。

## 站点账号管理

在 Gitea 注册专用 confidential OAuth 应用，精确回调为 `https://<站点>/chat/admin/oauth/callback`。
在服务环境文件设置 `CHAT_ADMIN_CLIENT_ID` 与 `CHAT_ADMIN_CLIENT_SECRET`。
管理员主动连接后申请 `read:user write:admin`，授权最长 15 分钟并绑定当前账号。普通聊天沿用原有权限。
先在隔离实例验证管理员授权和操作回读，再启用生产配置。

## 全站侧栏分批发布

1. 保存当前 Chat、Review、Office、同步服务和 Gitea custom 文件版本。分别准备服务回退单元或原镜像。
2. 先发布新版审核服务和本机工作台接线，再启动聊天服务，并完成普通用户和管理员的 OAuth 冒烟。
3. 将共享侧栏资源和最小模板差异合入现役 Gitea custom 树，在隔离实例和生产主页检查资源部署。Office、获奖及同步服务按各自发布说明更新。获奖接线依赖获奖服务的独立 PR。
4. 用合成申请验证管理员配置的模型。记录当前服务状态、设置启用状态和申请结果；使用站点 CA 检查完整页面、侧栏模式、审核接口及 Office 路由。

侧栏与工作台挂载共用 `LUOJIA_CHAT_ENABLED`。需要停用入口时可关闭该路由开关。回退审核 worker 时先停定时器，再等待进行中的任务完成。回退聊天时恢复上一个服务版本与 Gitea custom 差异。

## 珞珈开源现役实例

2026-12-04，在现役服务目录上替换文件并重启，发布工作台侧栏拆分与新手引导修复。聊天版本为
`be0a5e12802f28aad7cb0fd09ff486730f876962`（PR #79），左栏把「工具与用量」拆成任务示例、记忆、
用量与费用三个入口，帮助与新手引导增加问号图标，并移除与对话联网搜索重复的免费搜索页签。此前 21:55
已用同一方式发布 `976723c7f24d41a4b5b10a31db6d95b1386aa2f1`（PR #78）的新手引导遮罩高亮。
两次发布的备份、回退脚本与线上核对文件分别位于 `/opt/luojia/chat-sidebar-be0a5e1/` 与
`/opt/luojia/spotlight-976723c/`。

核对结果：`luojia-chat` active，工作目录仍为 `/opt/luojia/sitewide-ai-990213f/source`；线上
`chat.css`、`chat.js`、`chat.html` 哈希与合并提交一致；`/chat/` 含 `tools-examples`、
`tools-memory`、`tools-cost` 和 `icon-help`，不含 `tools-search`；`chat.js?v=workbench-5` 与
发布文件一致；`/`、`/api/healthz`、`/awards/health.json`、`/review/healthz`、`/chat/healthz`、
`/chat/panel/`、`/platform/api/v1/office/readiness` 均返回 200。Chat 单元测试 245 项通过、21 项
环境相关跳过；隔离 Chromium 固定页面验证左栏三项、图标、选中状态、草稿保留与帮助对话框通过。
浏览器登录后的真实聊天流程与商业模型调用 **NOT_RUN**。

回退时执行 `/opt/luojia/chat-sidebar-be0a5e1/rollback.sh`，恢复上一版三份聊天静态文件并重启
`luojia-chat`；更早的 PR #78 回退材料保存在 `/opt/luojia/spotlight-976723c/`。

2026-12-03，生产通过 Workbench 发布 `990213fb16febd6789da1e6b6cb2960d0a1d98bb`（PR #64，含 #57 与 #63）。
Chat 与 Review 从 `/opt/luojia/sitewide-ai-990213f/source` 运行，使用各自 systemd 的 `80-sitewide-ai.conf`。
Gitea custom 保留现役的新手引导、密码显示及获奖入口，叠加共享侧栏。Office 与上游同步镜像标签为
`luojia/sitewide-office:990213f` 与 `luojia/sitewide-sync:990213f`。获奖源码从
`/opt/luojia/awards/releases/sitewide-990213f` 挂载。

固定站点 CA 的生产探测验证了主站与获奖看板挂载侧栏、聊天面板与相关服务可达、静态脚本与合并源码一致，
以及未登录情况下审核设置和同步状态拒绝访问。普通账号与管理员均完成真实 Gitea OAuth 冒烟，独立管理员授权
流程通过。发布审核计时器已激活，空队列运行成功。隔离 HTTPS 验证通过 77 项（包含新手引导与侧栏共存）。
管理员需在发布审核页面配置模型。商业 API 的真实审查调用未运行。

回退材料存放于该发布目录的 `rollback/`。Chat 与 Review 回退时，先停审核 worker 计时器，再撤下上述
两份服务 drop-in，重载 systemd，并恢复先前服务。Gitea custom 恢复 `rollback/custom/` 对应文件。
Office 使用现役 Compose 参数加 `/opt/luojia/sitewide-ai-990213f/office.yaml`。同步使用原 Compose 配置，
通过 `REPOSITORY_SERVICES_IMAGE` 指定现役镜像。回退镜像 ID 见 `rollback/`，原获奖容器暂存为
`luojia-awards-before-990213f`。回退均保留生产数据库、队列和证明文件。

## PR #61 工作台改版（历史）

2026-12-01，PR #61 合并后通过 Workbench 部署 `1592befec4621cdcfeea673b605a6ecf4b983a8d`。新版工作台提供统一的响应式界面、默认显示单只宠物、上下文圆环和推理滑杆；普通未受保护目标分支支持确认后压缩合并。 [现役工作台](https://121.199.46.119:18443/chat/)

当时聊天服务的工作目录为 `/opt/luojia/chat-release-1592befec462/source`。同一发布目录的 `revision`、`deployed.json`、`systemd-candidate/` 和 `rollback/` 记录版本及回退单元。此前现役版本 `2738f4ebf187` 保留作回退。聊天服务复用 `chat-release-34064f695be2` 的 Python 运行时和依赖，清理任务仍从 `chat-release-83e945e2b9e3/source` 启动。这些目录仍有用途。

发布后核对了 systemd 实际进程的工作目录，聊天服务与清理计时器均为 active。平台首页、`/api/healthz`、`/chat/healthz` 和工作台页面返回 200，未登录会话接口返回 401。线上模板及主要静态文件与发布包内容一致。登录后聊天、商业模型调用及真实仓库写入在现网均为 **NOT_RUN**。相同源码在隔离 HTTPS 环境通过 60 项验证，使用真实 Gitea、PostgreSQL、Chromium 和本地模型协议替身。

本次仅替换 `luojia-chat.service` 的源码路径并重启该服务。回退时恢复本版 `rollback/luojia-chat.service`，执行 `systemctl daemon-reload` 和 `systemctl restart luojia-chat.service`，再通过同站 HTTPS 核对页面和健康检查。

## 历史发布记录

2026-11-25 在现役 HTTPS 站点启用。2026-11-27 升级至 `80267968b7acd35e0f4998037c27da4248843918`，2026-11-30 白天升级至 `b1c3008781c23d0043e302b15155e54fa6b8ac32`（集成基线合并聊天工作台分支后的版本），同日晚上升级至 `83e945e2b9e393c2d38509d754a446dbdd543818`（合并 PR #54）。Gitea 登录前首页和普通账号仪表板的共用导航提供入口，站点沿用内部 CA。 [现役工作台](https://121.199.46.119:18443/chat/)

实际 Compose 项目为 `luojia-b02-a8a11e8d`。维护时保留 `pr43-onboarding.override.json`，并使用现役目录中的 `chat.override.json` 挂载聊天套接字。聊天服务与清理计时器均已启用。当次发布源码、`deployed.json` 和上一版 systemd 单元快照位于 `/opt/luojia/chat-release-b1c3008781c2/`；上一版在 `/opt/luojia/chat-release-80267968b7ac/`，更早的 `77d16a5a791e` 保留为历史参照。所有版本复用 `/opt/luojia/chat-release-34064f695be2/` 的锁定 Python 3.12.16 运行时和依赖，本次未新增 Python 依赖。Agent 模式和审批记录使用现有轮次表，旧对话和回执继续保留。

2026-11-30 的升级带来三项新能力与桌面视图重做：记忆系统（新表 `chat_memory`）、免费搜索（新表 `chat_search_usage` 计每日配额）、费用明细（按单价表估算，新增 `turn_usage` 累计整轮 token）。迁移由 `ExecStartPre` 的 `flask --app chat.app migrate` 在启动时幂等执行，日志出现 `Chat schema v1 ready`。升级后核对：`/chat/healthz` 与站点首页 200；线上 `chat.js`/`chat.css` 含新入口（`showCapability`、`capability-dialog`）；`/platform/api/v1/chat/cost`、`/memory`、`/search` 返回 401（路由已挂载，未登录拒绝）；`chat_memory` 与 `chat_search_usage` 已建；Gitea 首页 200；`luojia-chat-purge.timer` 处于 active。浏览器登录后的完整聊天流程本次 **NOT_RUN**，商业模型调用 **NOT_RUN**。回退时把 `rollback/` 的两份 unit 装回 `/etc/systemd/system`、`daemon-reload` 并重启服务，新增表和既有数据保留。

2026-11-30 晚的升级把发布版本推进到 `83e945e2b9e393c2d38509d754a446dbdd543818`：议题与合并请求、发布、标签、仓库派生与删除、账号级操作（SSH 公钥、访问令牌、通知、星标、组织、资料）和站内搜索进入工作台，合并请求改由平台执行 squash 合并。按项目负责人 2026-11-30 的明确指示，本次不再要求 C08 受信门禁的审批与检查绑定；合并前只核对合并请求状态、目标分支和合并结果，回执记录合并提交。OAuth 授权范围扩为 `write:user write:repository write:organization write:notification`，已有会话需要重新登录一次才能使用新增的账号级写入。当次发布源码、`deployed.json`、`systemd-candidate/` 与上一版 unit 回退快照位于 `/opt/luojia/chat-release-83e945e2b9e3/`，上一版 `chat-release-b1c3008781c2` 保留。升级后核对：服务与清理计时器 active；`/chat/healthz` 与站点首页 200；线上 `chat.js` 含 `list_ssh_keys`、`call_account_api`、`search_platform`、`star_repository`；`/platform/api/v1/chat/cost` 返回 401；迁移日志出现 `Chat schema v1 ready`；进程工作目录指向新 release。第一次尝试用回环地址探测健康接口，应用按站点 Host 校验返回 400，脚本据此自动回退到上一版；改以站点地址探测后通过。发布审核服务 `/review/` 与 `/review/healthz` 返回 200，`/platform/api/v1/review/session` 返回 401。浏览器登录后的完整聊天流程与商业模型调用 **NOT_RUN**。

2026-12-01 的升级把发布版本推进到 `94ab9f1c2f9de37193855e3f9baa001b1f382a3d`，内容是把整个工作台界面按 DSH（DeepSeek Harness）搭配 dsh-claude-style 的实际渲染重做：侧栏 270px（品牌、新会话/搜索/插件/自动化任务/更多、工作区分组、按工作区分组的会话列表、账户行）、主区头部（标题、模式胶囊、对话/轨迹标签、会话菜单、右侧索引抽屉）、760px 对话列（用户气泡与编辑撤回图标、回执标题行、Markdown 正文、工具卡与待确认卡、回执动作行与用量）、就绪页（花标标题、用量面板、项目与模式胶囊）与输入区。模型回复改由新增的 `chat/static/markdown.js` 渲染（表格、任务清单、带语言标签与复制反馈的代码块、引用与链接安全规则）。所有样式在新增的 `chat/static/dsh.css`，动效包括回合淡入、状态点呼吸、抽屉滑入与统计格入场，`prefers-reduced-motion` 下全部关闭。

本次仍是纯静态改动（模板 + CSS + JS），没有数据库迁移，没有新增 Python 依赖；`ExecStartPre` 的迁移照常执行并记录 `Chat schema v1 ready`。当次发布源码、`revision`、`deployed-at`、`deployed.json`、`systemd-candidate/` 与上一版 unit 回退快照位于 `/opt/luojia/chat-release-94ab9f1c2f9d/`，上一版 `chat-release-83e945e2b9e3` 保留为回退点。同日又发布 `edb05aa524ad28d0ca3dff622ceb49abacdae532`，只补了一级标题字号（渲染器把 `#` 映射成 h1，原规则从 h2 起）；当次发布目录为 `/opt/luojia/chat-release-edb05aa524ad/`，上一版 `chat-release-94ab9f1c2f9d` 保留，重启后服务 active、`/chat/healthz` 与 `/chat/` 均 200、`/chat/static/dsh.css` 含 h1 规则。升级后核对：服务与清理计时器 active；`https://121.199.46.119:18443/chat/healthz` 与 `/chat/` 均 200（页面 35260 字节，含 `dsh.css`、`markdown.js`、`cc-dock`）；`/chat/static/dsh.css`、`/chat/static/markdown.js`、`/chat/static/pets/crab/idle.png` 均 200；`/platform/api/v1/chat/composer` 与 `/cost` 返回 401（路由已挂载，未登录拒绝）。经 unix socket 直连会因为 `HTTPS_REQUIRED` 返回 400，属预期，探测一律走站点地址。浏览器登录后的完整聊天流程与商业模型调用 **NOT_RUN**。

当时本机的 SSH 别名指向 `115.29.202.57`，该地址的 host key 已变化且 `herspacefly` 公钥被拒；实际站点与实例公网地址是 `121.199.46.119`，`herspacefly` 可以登录但没有免密 sudo。本次发布经 Workbench 以 root 执行：`workbench exec` 1.0.6 会丢弃带空格的单行参数，需要把命令写成多行字符串。发布脚本与源码包曾放在 `/tmp`，执行后已清理。

此前 11-27 的升级通过聊天服务健康与线上静态文件检查。隔离 Gitea 以普通账号和完整权限模式验证了无需选择工作区即可创建和替换仓库文件，并逐字节回读 10 MiB ZIP。专项用例共 25 项，包含原 README 创建、权限路由、版本绑定和二进制字节修改。上次发布验证了工作流已派发至 `queued`，实际 CI、测试和部署作业由仓库关联的 Runner 执行。

## 隔离 HTTPS 冒烟

脚本使用随机回环端口和临时目录，启动 Gitea 28.3.0 原生二进制、锁定的 Caddy 2.11.9、PostgreSQL 和 Chromium。Gitea 实例使用独立 SQLite，聊天服务使用真实 PostgreSQL，模型由 HTTPS 协议替身响应。测试退出时停止并清理临时实例。测试报告只保留检查名称和状态。

为测试准备 Gitea [原生发布二进制](https://dl.gitea.com/gitea/28.3.0/)、项目锁定 Caddy、PostgreSQL 的 `bin` 目录、Chromium 和已安装的 Playwright Node 包。脚本运行前校验 Gitea 和 Caddy 的二进制哈希。使用已安装 C03 锁定依赖的 Python 解释器运行。

```sh
python services/integration/chat/deploy/verify_real.py \
  --gitea <Gitea二进制> --caddy <Caddy二进制> --pg-bin <PostgreSQL-bin目录> \
  --browser <Chromium二进制> --playwright <node_modules/playwright目录> \
  --report /tmp/luojia-chat-report.json
```

加 `--scope-only` 可仅运行 Gitea OAuth scope 和禁用路由检查，此时无需传入 PostgreSQL、Chromium 和 Playwright。完整冒烟还覆盖站点级 OAuth 应用注册、网页入口、模型配置、流式回复及停止、对话分支及归档、附件与建库、Diff、复制 JSON 和路由回退。Compose 运行与商业模型 API 冒烟需在相应环境单独验证。
