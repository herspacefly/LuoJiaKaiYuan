# 一键同步外源仓库

完整代码闭环：原生 Gitea 项目页按钮 → 同源 Flask API → 加密持久队列 → 独立 Worker → 临时 Git 工作副本 → Gitea 原生 Git 推送 → 状态轮询与 Toast。不会操作平台裸仓库目录、修改上游核心或执行仓库代码；不新建账号系统。

2026-11-28 已在现役服务器部署，公开来源的导入及同步浏览器闭环已通过；见 [部署与回退](deploy/README.md) 及[现役证据](../../docs/acceptance/evidence/upstream-sync/live-deployment-2026-11-28/README.md)。真实私源 PAT 验收尚未运行。现有 C03 OAuth 只申请只读范围，本模块不扩大该登录的权限；当前 API 使用用户明确提供的 Gitea PAT 验证身份/实时写 ACL。它不是 Gitea Cookie 或只读 OAuth 登录后便自动拥有写授权。

## 代码入口

- `api.py`：`POST /api/repos/<repoId>/sync`、`GET /api/tasks/<task_id>/status`、身份与仓库写权限。
- `queue.py`：SQLite 持久 FIFO；跨进程事务 claim、每仓库单个活动任务、幂等键、租约、过期和加密凭据清除。
- `worker.py`：独立消费者，执行前与推送前再次查 ACL，所有普通异常记 Failed；SIGTERM/SIGINT 中断清理。
- `git_sync.py`：`synchronize()`，身份、ASKPASS、fetch、merge、abort、推送 CAS 和最终引用核对。
- `static/sync-fork.js`：原生按钮、授权对话框、防重复点击、串行轮询、可恢复任务 ID、Toast 和文本诊断。
- `infra/platform/gitea-custom/public/assets/luojia-sync-fork.js` 是发布副本；测试要求与 canonical 文件逐字节相同，改动时同步复制。footer 已引用该资源。

## 安装及一次配置

Python 3.12+、Git、HTTPS Gitea/API，以及独立服务 UID。只依赖项目已经使用的 Flask/cryptography/gunicorn；固定版本在 requirements.lock，前端生产无 npm 依赖。

```sh
python3 -m venv .local/sync-env
.local/sync-env/bin/pip install --only-binary=:all: -r services/upstream_sync/requirements.lock
mkdir -p .local/sync/state .local/sync/work
chmod 700 .local/sync .local/sync/state .local/sync/work
.local/sync-env/bin/python - <<'PYGEN'
from pathlib import Path
import os
from cryptography.fernet import Fernet
p=Path('.local/sync/key')
fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
with os.fdopen(fd,'wb') as f:f.write(Fernet.generate_key())
PYGEN
```

创建 `.local/sync/config.json` 并 `chmod 600`。路径必须替换为本机绝对路径（不要把占位配置当部署成功）。API 与 Worker 必须使用相同 UID、配置、密钥、队列文件和本机工作盘。

```json
{
  "public_origin": "https://code.example.edu",
  "gitea_origin": "https://gitea.internal.example",
  "ca_file": "/run/config/combined-public-and-platform-ca.pem",
  "key_file": "/ABSOLUTE/PROJECT/.local/sync/key",
  "state_dir": "/ABSOLUTE/PROJECT/.local/sync/state",
  "work_root": "/ABSOLUTE/PROJECT/.local/sync/work",
  "command_timeout": 300,
  "total_timeout": 1800,
  "upstream_hosts": ["github.com", "gitlab.com", "codeberg.org"],
  "upstreams": {
    "123": {
      "url": "https://github.com/OWNER/UPSTREAM.git",
      "branch": null,
      "username": "x-access-token"
    }
  }
}
```

- repoId 是 Gitea 官方 API 返回的数字 ID。目标 URL 由固定 Gitea base + 实时仓库 full_name 拼接，不信任浏览器指定内部地址/磁盘路径。
- 外源地址优先使用后端登记的 `upstreams`；未登记时读取 Gitea 原生迁移元数据 `original_url`。老式 Git-only 导入不一定有该字段，需一次登记。URL 必须 HTTPS、无凭据/查询串，且域名在运维批准的白名单中；不接受 POST 任意 URL，禁止 Git 本地/SSH/重定向传输。
- `branch:null` 读取上游 HEAD 分支，无法读取时才按 main/master 查找。平台目标分支始终取实时 default_branch，不允许客户端任意改写其他分支。
- GitHub 使用 x-access-token；其他 HTTPS 提供商可在登记项配置适用用户名（如 GitLab oauth2）。SSH 未启用，不能将 SSH Key 或任意命令放进请求。
- ca_file 可省略以使用系统 CA；若填入，必须同时信任平台和上游所需的根证书，禁止 sslVerify=false。

## API 与 Worker 启动

在仓库根目录，分别运行两个服务进程（生产由 systemd/容器监督）。API 不在请求线程执行 Git。

```sh
export SYNC_CONFIG=/ABSOLUTE/PROJECT/.local/sync/config.json
.local/sync-env/bin/gunicorn --bind 127.0.0.1:8000 --workers 2 --threads 4 'services.upstream_sync.api:application()'
# 另一个相同环境/UID 的终端：
.local/sync-env/bin/python -m services.upstream_sync.worker
```

SQLite 队列支持**同一主机、同一普通本地文件系统**上的多个 API/Worker 进程，不支持共享 NFS 或跨主机扩展；需要横向扩展时迁移到团队批准的共享队列。当前每仓库一个活动任务、全局最多 100 个活动任务/10000 条保留记录、每账号每小时最多 20 次新任务，终态保存 7 天，排队授权最多保留 1 小时。相同账号/请求键重复提交返回同一任务；请求键只保存 SHA-256 摘要。另一账号只得到 Busy，不得到别人的任务 ID。

Running 任务有执行租约（总预算 + 60 秒），崩溃后过期记 Failed、清除密文，不自动重放可能已经推送的任务。普通异常会清理工作目录并写 Failed。存储本身不可用时无法保证立刻持久写 Failed，API 返回 503，Worker 重试并由恢复后的租约处理，不伪造成功。

## 原生项目页和路由接线

在站点当前 TLS 配置的通用 Gitea代理**之前**加入 `Caddy.fragment`，把 `sync-api:8000` 换为 API 的真实内部地址。若 API 在宿主机，需按实际网络绑定/防火墙安排，不能把容器中的 127.0.0.1 当作宿主机。API 用配置的公开 Host 校验请求；TLS 终止代理必须保留原始 Host。

此片段只转发约定的两个 API 路径，不开放通用 `/api/*`，不替换既有认证/Origin/安全门禁。维护候选 Caddy 默认拒绝 Git 写入，不能只加入片段就宣称生产可写；API、Git HTTPS 和原生门禁需按实际部署单独验收。

部署 Gitea custom 时保留原主题，并合并 footer 中新增 script；应用 footer 需按该实例方式重启/加载模板。footer 使用 Gitea 模板的 `.Permission.CanWrite` 按代码写权限输出仓库 ID 与归档/mirror 标记，按钮只在仓库主页（默认分支）出现。不能假设原生页面 Cookie 能调用私库 REST API；真实浏览器测试已确认该假设会导致 404，因此正式接线使用模板数据，避免私库按钮消失。真正提交仍使用 API 验证的 PAT 身份，不信任模板属性或前端检查。只读页面不会加载该原生按钮。

首次点击要求显式配置平台 Token（read:user、write:repository）和可选上游只读 Token，及其**对应域名**。PAT 对应域名必须与后台实际源一致，防止把 GitHub 凭据交给其他平台。公开源无需上游 PAT；GitHub 私源需限定源仓库的 Contents 只读权限。平台 Token 只用于平台，源 Token 只用于 upstream fetch；不使用管理员 Token。

Token 仅在当前页面内存及任务加密载荷中保留，不写 URL、localStorage、sessionStorage 或 Git remote/config。浏览器 sessionStorage 只保存请求键和任务 ID，刷新后重新授权可继续查询；存储被禁用或读写失败时降级为页面内存，损坏或格式不符的记录被丢弃；查询网络失败不等于服务端失败，保留任务标识。终态清除该标识和数据库中的凭据密文。页面离开释放内存引用，不声称 Python/浏览器已安全零化内存或 SQLite 已擦除所有旧密文页。

若在自有组件中使用而不自动挂载：

```html
<script src="/assets/luojia-sync-fork.js?v=2" data-manual defer></script>
<div id="repository-actions"></div>
<script>
// 在脚本加载及 DOM ready 后调用；React 可在 useEffect 中调用并返回 dispose。
document.addEventListener('DOMContentLoaded', () => {
  const dispose = window.LuoJiaSyncFork.mount({
    document,
    container: document.querySelector('#repository-actions'),
    repoId: 123
  });
  // 组件卸载时调用 dispose()；它只停止客户端轮询，不取消后台任务。
});
</script>
```

## 接口示例

```http
POST /api/repos/123/sync
Authorization: Bearer <当前用户的平台PAT>
Origin: https://code.example.edu
Content-Type: application/json
Idempotency-Key: <每次操作新建、重试时复用的UUID>

{"upstream_token":"<可选的上游只读PAT>","upstream_host":"github.com"}
```

返回 202：`{"task_id":"不可预测ID","status":"Queued"}`。Token/URL/分支身份不能出现在查询串；未知请求字段被拒绝。

AI 工作台用当前用户的 OAuth 和同一 API 同步已登记的公开上游。
`GET /api/repos/<repoId>/sync` 在原生仓库权限校验后返回来源、默认目标分支和 `expected_config`。
在对话确认后，工作台带该指纹以及短期授权到期时间提交，后台在执行前及推送前复查授权。
私有上游仍从原生一键同步表单填写专用读取凭据。进度可在工作台按任务编号查询。

```http
GET /api/tasks/<task_id>/status
Authorization: Bearer <同一任务所有者当前有效的平台PAT>
```

```json
{
  "task_id": "...",
  "status": "Failed",
  "phase": "merge",
  "code": "MERGE_CONFLICT",
  "message": "发生冲突，需手动解决；合并已中止，未推送。",
  "error_log": "发生冲突，需手动解决；合并已中止。",
  "target_may_have_changed": false
}
```

状态为 Queued/Running/Succeeded/Failed，phase 是真实阶段（clone/fetch/merge/authorize_push/push/verify 等），不伪造字节百分比。查询先认证身份，再核对任务所有者及实时仓库写 ACL；撤权后返回 404。Origin 必须同源，不启用 CORS，不从 Cookie/代理身份头授权，所以不把 Gitea Cookie 当作写入凭据。

重要错误：400 BAD_REQUEST（含控制字符、非 ASCII 或无法安全传入 Git 的上游 Token）；401 UNAUTHENTICATED；404 NOT_FOUND；409 REPO_BUSY/IDEMPOTENCY_CONFLICT；429 RATE_LIMITED；503 QUEUE_FULL/GITEA_UNAVAILABLE/STATE_UNAVAILABLE。任务内还有 MERGE_CONFLICT、MERGE_FAILED（含无共同历史等）、TARGET_CHANGED、AUTH_FAILED、UPSTREAM_AUTH_REQUIRED、NOT_FOUND_OR_NO_ACCESS、TIMEOUT、NETWORK_ERROR、CLEANUP_FAILED、WORKER_LOST、CANCELLED。诊断只向仍有写权限的任务所有者显示；Git 诊断经过脱敏，其他异常只记录安全类型/阶段，不返回凭据或包含局部变量的原始堆栈。

## Git 细节及失败恢复

物理位置是 `work_root/<task_id>/sync-随机值/checkout`，它是可丢弃的正常 clone，**不是 Gitea 的裸库目录**。在裸库直接 checkout/merge 不合适，也会绕过平台存储和接收控制。

Git 身份明确通过 `git config user.name <平台login>`、`user.email <平台email>` 动态设置；隐藏邮箱时使用 noreply 标识。身份只决定合并作者，不会赋予 push 权限。HTTPS 凭据由 `GIT_ASKPASS` 通过各命令的独立环境注入，关键位置在 `git_sync.py` 的 `target_credential/source_credential` 和 run()。代码禁用继承的 credential helper、Git trace/系统/全局配置与客户端 hooks；不运行上游脚本或子模块更新。

先克隆平台分支，确保 upstream remote 存在/URL 正确，fetch upstream，merge 对应分支。冲突立即 merge --abort，不 push；其他 merge 错误也终止。推送前检查旧平台 commit 是本地新 HEAD 的祖先，再用精确旧 OID lease 推送单一目标分支；并发写入会拒绝，不丢弃平台提交。服务器原生权限、保护分支、签名/检查门禁仍可拒绝，不关闭它们。

本功能**不是镜像覆盖**，不强制 reset/rebase 到上游，不同步删除、所有标签、LFS 实体、Issues/PR/Wiki；无共同历史不自动 allow-unrelated-histories。若分支要求签名提交或其他人工门禁而拒绝，任务失败，须走相应流程。

默认单条命令最多 300 秒，整个 Git 阶段最多 1800 秒；有界输出及进程组超时清理复用 repository_import。成功/失败/正常信号中断清理临时目录。断电/SIGKILL 无法保证 finally 执行；停下 Worker 并确认无残留 Git 进程后，可对照终态任务 ID 清理对应专用工作目录，不能泛删活跃任务或 Gitea 数据卷。推送超时、Worker 丢失或取消时目标可能已改变，查看 target_may_have_changed 并核对平台后再提交，不自动回滚他人的提交。

## 升级及回退

先在隔离环境备份并验证服务配置、加密密钥和 SQLite 状态；备份也必须保持专用 UID/0600。暂停接收新任务，让已有任务完成后再停止 API/Worker，避免升级途中取消已开始的推送。当前 schema 在事务内初始化，兼容补充 `changed` 列，不修改 Gitea 数据库。

回退时移除新增脚本引用及两个 API 的代理片段，保留原主题及 `luojia-repositories.js`；先等待活动任务结束，再停止本服务。保留队列、密钥及脱敏证据用于核对，不删除平台仓库或重置已同步的提交。若必须撤销已推送的合并，应由仓库有权用户审查后创建 revert 提交，不以旧引用强制覆盖。

## 验证及范围

```sh
.local/sync-env/bin/python -m unittest discover -s services/upstream_sync/tests -v
npm ci --prefix services/upstream_sync/tests/ui --no-audit --no-fund
NODE_PATH=services/upstream_sync/tests/ui/node_modules node --test services/upstream_sync/tests/test_ui.cjs
# 独立临时 Gitea/HTTPS 协议夹具，需要 Docker、openssl、锁定镜像；控制进程 UID1000 或 root：
sudo .local/sync-env/bin/python -m services.upstream_sync.tests.verify_https_sync
```

Python 测试覆盖平台 API 异常结构安全返回 503、非法凭据在入队前拒绝、ACL/撤权、持久队列/单次 claim、加密/清理、幂等、工作中断、真实 Git clean/conflict/race/master。UI 用 jsdom 验存储禁用/损坏/删除失败的降级与重试、防抖、Loading、轮询、刷新恢复、Token 不入存储、错误不变 HTML 和授权输入清除。HTTPS 集成实际走 API→队列→Worker→真实 Gitea，验证合并及冲突 abort/no-push；源是本地私有 GitHub 协议夹具，不是真实 github.com 私库。另有真实 Chromium 自动化端到端检查，覆盖原生登录、服务端模板按钮、授权输入、单次提交、轮询成功/冲突 Toast、平台两边历史保留、冲突 abort/no-push、凭据不入浏览器存储及临时目录清理；夹具仍不是真实 GitHub 私源。此前的隔离验证不等于生产结果；本轮现役自动化验收另见部署证据，人工验收未运行。

运行真实浏览器检查：

```sh
PLAYWRIGHT_BROWSERS_PATH=$PWD/.local/sync-browsers node services/upstream_sync/tests/ui/node_modules/playwright/cli.js install --with-deps chromium --only-shell
# 安装依赖可能需要管理员权限。控制进程 UID1000 或 root：
PLAYWRIGHT_BROWSERS_PATH=$PWD/.local/sync-browsers NODE_PATH=$PWD/services/upstream_sync/tests/ui/node_modules .local/sync-env/bin/python -m services.upstream_sync.tests.verify_browser_sync
```

CI 在全新 VM 安装浏览器系统依赖；本地无 sudo 时可从系统包仓库下载并解压缺少的开发共享库到被忽略的 .local，再设置 LD_LIBRARY_PATH。本次本地使用 libnspr4/libnss3/libasound2t64 的项目内提取目录，没有更改生产服务器。浏览器只 pin 从通过 CA/名称校验的连接取得的精确叶证书公钥，不全局忽略 HTTPS 错误。

证据及 CI 结果与代码 SHA 绑定，不沿用其他任务的 PASS。

安全边界：使用独立低权限 UID/隔离 Worker，限制网络、磁盘、内存、CPU、进程及日志。API 和 Worker 共享专用加密队列，不共享平台数据目录/Docker socket；密钥不进 Git、镜像或前端。Git 完整性不等于 secret/SAST/SCA 或发布授权；新代码进入目标仍受平台原生安全策略约束。
