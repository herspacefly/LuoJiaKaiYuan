# T-B06 一致备份与空白恢复

本流程只覆盖本轮单服务器、固定无害演示。它把 Gitea/集成数据库、Git 与应用持久数据、平台配置、B08 策略和必要密钥作为一个 checkpoint；Runner/扫描工作区、缓存、作业容器、活动租约和会话不属于平台备份。压缩包生成不等于恢复通过。

## 安全边界与对象

`b06-policy.json` 固定候选目标为日备份（RPO 24 小时）和 RTO 2 小时。实际 RPO 从最近一次成功 checkpoint 到故障时刻计算，RTO 从开始恢复到数据、权限、入口策略及重启复验全部完成计算。未实测或超时不得写“达标”。

备份分为：

- `platform-data.tar.gz`：`gitea`/`integration` 的 PostgreSQL 逻辑转储、`gitea_data`、配置模板及 B08 代码/策略；绝不热拷 PGDATA。逻辑库和 Git 数据本身可能包含私有代码、账号摘要及旧 Token，数据包同样按机密资料保管，不能因内部目录叫 `public` 就公开。
- `platform-secrets.tar.gz`：`.local/app.ini`、七项平台秘密（包含独立的 LFS JWT 密钥）、`gitea_config` 和含开发 CA 私钥的 Caddy 数据/配置。只通过独立受控渠道保管，不提交仓库或放入验收附件。
- `backup-index.json`：checkpoint、逐文件大小/SHA-256/类型、分包摘要、排除项和默认关闭状态，不含秘密内容。
- `maintenance-receipt.json`：全部写入口、队列/Runner/扫描回调、事务及残留检查的同一 checkpoint 收据。

当前格式为 `tb06-bundle-v2`，保留空目录（包括空 Git 仓库的 objects/refs）和数据文件原有普通权限位（包括 B08 的 `0555` hook）；旧 v1 包不能证明这些对象完整，需要用当前工具重新采集。所有恢复目录以 `0700` 限制遍历，秘密文件为 `0600`。

内部相对符号链接只有在解析后仍位于各自数据树时才可归档；绝对、`..` 逃逸、设备文件、套接字、重复路径和符号链接祖先全部拒绝。恢复目标必须是本工具刚标记且仍为空的绝对路径，任何已有文件都会拒绝覆盖。

## 停写、队列和残留

先关闭或暂停 HTTP Git、SSH、Web/API 写、merge/import/mirror，再暂停 C04 任务领取、扫描回调与定时器。若这些组件在本轮 B02/B08 平台从未部署，可记录 `not_deployed`，但必须附真实检查；不能把“没有看到任务”当作已暂停。

B04 固定 Runner 提供真实暂停入口：

```bash
python3 infra/runner/lifecycle.py \
  --config /opt/luojia/b04-demo/infra/runner/controller.json \
  --state /var/lib/luojia-b04-controller pause
```

该操作先持久化 `paused.json`，在同一全局锁内精确回收本任务容器并复查零残留；任何未知身份或清理失败都保持暂停。维护完成后仅可用既有的 `recover` 恢复，它会再次核对专用 daemon、镜像、策略和残留后才删除暂停标记：

```bash
python3 infra/runner/lifecycle.py \
  --config /opt/luojia/b04-demo/infra/runner/controller.json \
  --state /var/lib/luojia-b04-controller recover
```

C04 的暂停/旧租约关闭属于其可信控制器接口，B06 不直接改 C04 数据表。该服务已部署时，必须由 C04 交付的可信操作收据证明 worker 全部 paused、running 为 0、旧 lease 已关闭；缺接口或检查失败时备份命令拒绝。恢复目标不部署 C04、Runner 或扫描控制器，故不会因数据库内容存在而自动领取旧任务。

维护收据只允许以下精确结构；`issued_at` 最长 30 分钟，`evidence` 每项都必须为 `PASS`：

```json
{
  "version": "tb06-maintenance-v1",
  "checkpoint_id": "checkpoint-20261116-example",
  "issued_at": "2026-11-16T12:00:00Z",
  "source_project": "luojia-b02-1234abcd",
  "writers": {
    "http": "closed",
    "ssh": "closed",
    "web": "closed",
    "api": "closed",
    "merge": "closed",
    "import": "closed",
    "mirror": "closed",
    "queue": "not_deployed",
    "runner": "paused",
    "scanner_callbacks": "not_deployed",
    "schedulers": "not_deployed"
  },
  "in_flight_transactions": 0,
  "residue": {
    "running_jobs": 0,
    "owned_job_containers": [],
    "job_workspaces": [],
    "active_leases": 0
  },
  "evidence": [
    {"check": "actual operator check identifier", "result": "PASS"}
  ]
}
```

## 备份

先把秘密备份父目录建成当前操作身份拥有的 `0700` 目录；不要放在仓库。`plan` 不联系 Docker：

```bash
python3 scripts/tb06_platform_backup.py plan
python3 scripts/tb06_platform_backup.py backup \
  --maintenance-receipt /secure/tb06/maintenance-receipt.json \
  --output /secure/tb06/checkpoint-20261116
python3 scripts/tb06_recovery.py verify \
  --bundle /secure/tb06/checkpoint-20261116
```

部署使用额外 Compose 文件时逐个按原顺序传 `--compose-file`；目前只接受相对审定布局仅调整 `mem_limit`/`cpus` 的覆盖文件，新增服务、挂载、网络或其他语义变化会在停服务前拒绝，不能悄悄漏备。镜像必须与本版本 `images.lock.json` 的摘要相同。`--platform-dir` 指向实际 `.local` 与容器项目，`--config-source` 指向已审 B06/B08 源码。工具会：

1. 校验收据、项目名、秘密权限和目标目录；
2. 先停 Caddy/Gitea，确认只剩 PostgreSQL，并检查两个库已无应用客户端连接；外部数据库客户端仍须由可信操作者停用并保持整个采集窗口停止，不能只提交一份收据；
3. 用运行中的 PG17 对两个库执行 custom-format 逻辑转储，并导出不含口令的角色定义；
4. 停 PostgreSQL，确认三个平台服务全停，再从停止容器复制四类非数据库持久树；
5. 删除已知会话目录，只复制恢复必需的 `.local` 文件，不复制工具缓存和 CA 导出；
6. 生成分包和清单，逐成员读回验证。成功和失败都不会自动重启源平台。

失败时保留停止状态与私有 staging 供限定范围诊断；不要跳过缺失对象、改为热拷 PGDATA或直接开放入口。确认备份完整后，源平台恢复仍需先复核 B08 关闭策略；Runner 的 `recover` 与平台 `up` 分开执行。

## 空白恢复

先核对目标项目名、端口、卷和容器均不存在；目标路径必须位于本轮独立临时目录：

```bash
mkdir -m 700 /secure/tb06/restore-target
python3 scripts/tb06_recovery.py prepare-target --target /secure/tb06/restore-target
# 保存输出的一次性 target_id；一小时内使用。
python3 scripts/tb06_recovery.py restore \
  --bundle /secure/tb06/checkpoint-20261116 \
  --target /secure/tb06/restore-target \
  --target-id tb06-target-REDACTED
python3 scripts/tb06_platform_restore.py apply \
  --target /secure/tb06/restore-target \
  --target-id tb06-target-REDACTED \
  --project luojia-b06-1234abcd \
  --https-port 19443
```

`apply` 要求宿主身份为 root 或 UID 1000；root 模式仅把恢复后的 Gitea/.local 树改回审定 UID/GID 1000。它拒绝 8443、外部项目名、既有容器/卷和会话目录，创建新卷、逻辑恢复两个数据库、复制持久树后再次停止全部服务。`RESTORE_LOCKED.json` 与 `APPLIED_LOCKED.json` 都保持 writers/queue/runner/scanner callbacks/egress 为 false。这些文件只是记录；真正的约束是在建容器前重写应用配置：Gitea 只监听容器 loopback，Git/SSH/OAuth/Actions/mirror/webhook 等入口关闭，Caddy 对外固定返回 `503 LJ-B06-RESTORE-LOCKED`，应用和数据库只加入内部网络。即使随后误执行普通 Compose `up`，也不会恢复原有开放入口。

恢复仅支持本工具审定的相同配置版本；包内 Compose/脚本/策略与当前源码不一致时拒绝执行，不能用新脚本自动启动未经复核的旧配置。保留账号、密码和 ACL，但删除 API Token、OAuth 授权/一次性码和 2FA 一次性恢复码，并轮换用户 remember-me 校验值，旧登录 cookie 不得复活。若 integration 库包含 C04 表，当前适配器拒绝完成恢复，须先接入 C04 可信租约/会话失效适配器；本轮演练不部署该服务。

工具在消费空白目标前按精确 Compose project 标签检查容器、卷和网络。`up --wait` 失败也会尝试停止恢复目标 PostgreSQL；若停止命令本身失败，错误结果把 `services_started` 记为 `null`，表示状态未知。此时必须先对精确项目执行 `docker compose stop` 和 `ps --status running`，确认无运行服务后才能诊断或删除，不能把错误输出当作已停止证据。

不得把原项目名、原卷或原 8443 端口作为恢复目标。失败后只处理精确 `luojia-b06-<8hex>` 项目；禁止 `docker system prune`、模糊卷名或删除源项目。秘密包、恢复目录和临时凭据都不得进入 Git。

## 验证、开放与回退

恢复后只能由可信操作者使用受控验证 profile 临时启动；公共 Caddy 保持拒绝，必要读写仅在容器 loopback 或 B08 固定白名单网关验证，不部署 Runner/C04/扫描回调。解除锁不是删除 JSON 文件，必须在入口保持关闭时重同步并逐库核验 B08 delegate/native/双 hook、策略摘要和新建的最小权限身份，接入当前可信 admission 与最小入口白名单，再完成下列正反例。没有这些运行附件时保持关闭。逐项保存脱敏结果：

1. 登录正例及旧会话/错误身份反例；公开 clone、私有 clone ACL 正反例；
2. 公私仓库数，main SHA、tag，`git fsck --full`；
3. PR、Issue、组织团队/成员/仓库 ACL；附件/LFS/Packages 若关闭，核对配置仍关闭而不是伪造对象；
4. B08 策略、双 hook、受保护入口和 SC-09 正反例；规则缺失、hook 漏装或未知入口必须保持不可写；
5. 重启恢复实例后重复对象摘要、权限反例与 B08 检查；
6. 记录 checkpoint、故障假设时刻、备份窗口、RPO、恢复开始/完成、RTO、缺失对象和清理结果。

只有这些检查及独立评审通过后才能在本轮范围解除恢复锁。脚本不会自动解除锁。若验证失败，保持源平台不变、恢复目标停止；回退是删除精确临时项目并重新从同一已验证 checkpoint 恢复，不把失败目标反向覆盖源平台。

## 可复跑的受限演练

`scripts/verify_tb06_recovery.py` 在已核对资源的服务器上以 root 和 Python 3.12 运行：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/verify_tb06_recovery.py \
  --d08-root /opt/luojia/d08-18051ca \
  --report /secure/tb06/recovery-report.json
```

它创建自己的三服务 B02 源实例和 B06 空白目标，使用 29443/29444 两个空闲 loopback 端口；生成固定无害样例，实际采集、恢复、比对、扫描、重启，然后删除自身项目的容器/卷/网络及含秘密工作目录。现有平台和部署文件不属于操作目标。运行前需确认 D08 的审定部署及 Python 环境仍与策略匹配；不自动重新激活或升级 D08。实际结果以证据目录报告为准，失败报告必须保留。该手动演练不等于已经建立日备份调度、异地保管或生产恢复 SLA。
