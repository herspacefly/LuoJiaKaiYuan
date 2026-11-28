# 一键同步外源仓库：本次验证证据

本页保存 PR #48 合并前的验证范围；后续真实服务器部署与 GitHub 公开源结果见 [现役部署](live-deployment-2026-11-28/README.md)。原 source-manifest.json 对应合并前文件，部署版本使用新目录的清单。

2026-11-28，在任务副本 `LuoJiaKaiYuan-upstream-sync`、分支 `codex/upstream-sync-PYbCu` 完成本地实现与隔离联调。来源及部署说明见 [服务 README](../../../../services/upstream_sync/README.md)；本轮 PR 审查与修复见 [review.md](review.md)。本次测试文件与产品文件的 SHA-256、基线 SHA、运行版本见 [source-manifest.json](source-manifest.json)。只在这些文件内容不变时适用这些结果，后续提交需按影响复验。

| 层次 | 实际命令（项目根目录） | 结果 | 证据 |
| --- | --- | --- | --- |
| 后端单元、权限替身、并发队列和真实本地 Git | `.local/sync-env/bin/python -m unittest discover -s services/upstream_sync/tests -v` | PASS：22 项 | [backend-tests.txt](backend-tests.txt) |
| jsdom 页面交互 | `NODE_PATH=services/upstream_sync/tests/ui/node_modules node --test services/upstream_sync/tests/test_ui.cjs` | PASS：11 项 | [ui-tests.txt](ui-tests.txt) |
| 实际 API、加密队列、Worker、HTTPS、真实 Gitea | `.local/sync-env/bin/python -m services.upstream_sync.tests.verify_https_sync` | PASS：13 项 | [https-queue-worker.json](https-queue-worker.json) |
| Chromium 原生项目页端到端 | `PLAYWRIGHT_BROWSERS_PATH=.local/sync-browsers LD_LIBRARY_PATH=$PWD/.local/browser-libs/extracted/usr/lib/x86_64-linux-gnu NODE_PATH=$PWD/services/upstream_sync/tests/ui/node_modules .local/sync-env/bin/python -m services.upstream_sync.tests.verify_browser_sync` | PASS：浏览器 7 项、平台结果 5 项 | [browser-queue-worker.json](browser-queue-worker.json) |
| 共用夹具的原私库导入回归 | `python3 -m unittest discover -s services/repository_import/tests -v` | PASS：14 项 | [import-regression.txt](import-regression.txt) |
| 原私库导入 HTTPS 回归 | `python3 -m services.repository_import.tests.verify_https_gitea` | PASS：17 项 | [import-https-regression.json](import-https-regression.json) |
| 独立进程启动冒烟 | 两进程 Gunicorn factory + 独立 Worker CLI + 本机 HTTP 未授权查询 | PASS：启动、共享状态、401 | [startup-smoke.json](startup-smoke.json) |
| 语法、依赖、空白 | `python -m compileall -q services/upstream_sync services/repository_import`、两份 JS 的 `node --check`、`pip check`、`git diff --check` | PASS | 本次执行退出码 0；不是业务验收 |

本轮重新执行表中后端、UI、HTTPS、Chromium 及语法/依赖检查；原私库导入与进程启动证据来自同日初始实现 `31af88f`，对应实现/夹具/启动配置本轮未改变，未将其冒充新增实测。远程 CI 会按新 head 重跑两个工作流。

浏览器流程实际经过：原生 Gitea 登录 → 服务端模板输出写权限仓库 ID → 项目主页按钮 → 授权对话框 → 单次 POST → SQLite 队列 → 独立消费者 → Git fetch/merge/push → GET 轮询 → Toast。验证成功时上游与平台两边历史保留，制造冲突后 abort、无 push、平台引用未变，任务终态清除凭据密文、临时目录清理；只记录布尔结果和固定诊断，不输出随机凭据。

本次排查并修复：原生 Cookie 在私库 REST 读取上返回 404 导致按钮不显示（改用 Gitea 写权限模板数据）；隔离测试 Gitea 重启后的 Docker 随机映射端口变化（重新查询绑定）；测试控制代理缺少 PUT（补齐后验证冲突准备）。这些是本次可复现结果，不继承旧 PR 的通过结论。

所有源端 HTTPS 使用本地私有 GitHub smart-HTTP 协议夹具，测试专用 transport 仅将固定测试源地址改写为该夹具。目标是真实锁定的 Gitea；最小平台 Worker PAT 为 `read:user,write:repository`，随机凭据仅用于临时对象。容器运行 UID1000、只读根、cap-drop、资源限制，无 Docker socket 挂载，不执行源仓库代码。测试控制器需要本机 Docker 权限，与生产 Worker 权限不同。浏览器证书 pin 先通过 CA 与名称校验，不全局忽略 TLS。

GitHub/GitLab/Codeberg 真实网络、私库 PAT/组织 SSO、现役部署、人工浏览器验收及生产安全门禁均为 **NOT_RUN**，不把协议夹具当作真实 GitHub 验收。公开源可以不填上游 Token；私源需要指定仓库的只读授权。API 使用显式平台 PAT，不扩展现有只读 C03 OAuth。密钥、队列和工作目录需要专用 UID/隔离及配额；此 PR 不自动开启站点写入口或降低原生保护。

CI 工作流随代码提交，远程运行结果以 PR 的精确 head SHA 为准，本地证据不冒充远程 CI。无本次遗留测试容器；必要依赖缓存、源代码及证据保留在工作副本，未清理其他工作区或生产数据。
