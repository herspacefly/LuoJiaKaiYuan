# T-B07 单服务器复现与维护手册

本手册只编排仓库现有的 B02 平台、B04/B05 专用执行环境、B08 接收保护以及 B06 备份恢复工具，不创建第二套 Compose 或执行后端。适用范围是单服务器、固定受审无害样例演示；任意上传代码、生产部署和完整可信合并不在本结论内。

当前 B07 基线已经包含 B02、B05、B06、B08。B06 的最终受审源码为 `a3949014bd94b9f5e25aaf5d941d83b22c9f34a5`，合并提交为 `ab653cb1619571dc6cfa1deea31dedcda10e838a`；集成预检会核对交接状态和 B06 的十个验收源码摘要，不以文件存在代替接口就绪。

## 唯一部署与安全边界

- 平台仍由 [platform/compose.yaml](platform/compose.yaml) 管理：Gitea 28.3.0、PostgreSQL 17.11、Caddy 2.11.9，镜像均由 [images.lock.json](platform/images.lock.json) 的 `linux/amd64` 摘要绑定。
- 唯一宿主发布端口为 `127.0.0.1:8443`；Gitea `3000`、PostgreSQL `5432` 只在内部网络。SSH 写入口和主实例仓库写入口默认关闭。
- 平台资源上限为 Gitea 2 CPU/2 GiB/256 PID、PostgreSQL 1 CPU/1 GiB/128 PID、Caddy 0.5 CPU/256 MiB/64 PID；这只是受控演示配置，不是生产压测结果。
- 平台持久卷只有 `postgres_data`、`gitea_data`、`gitea_config`、`caddy_data`、`caddy_config`。Runner 工作区、扫描缓存、作业容器、一次性身份和活动租约不属于平台备份。
- B04 使用专用 daemon；作业保持 `network=none`、只读根、无宿主挂载、无特权、无平台或执行 daemon socket。不得把平台 daemon 作为 Runner 后端。
- B08 只开放固定 HTTP Git、SSH Git、Web 编辑、REST 编辑演示入口；PR merge、新库自动初始化、fork、模板、导入/镜像、tag/Release 等未覆盖入口继续关闭。

机器可读真源是 [b07-operations.json](platform/b07-operations.json)（`tb07-operations-v2`）。查看命令只打印步骤，不执行：

```bash
python3 scripts/tb07_preflight.py show source-preflight
python3 scripts/tb07_preflight.py show first-install
python3 scripts/tb07_preflight.py show upgrade-rollback
```

## 预检与首次安装

从仓库根执行只读源码预检。它核对配置中的安全标记、摘要锁、凭据位置、B08 关闭入口和禁用危险清理命令；预检不读取 `.local` 秘密，也不联系 Docker 或服务器。实际资源、挂载和网络须由部署探针核验：

```bash
python3 scripts/tb07_preflight.py check --level local
```

`PASS` 只表示本地操作源一致，不表示部署或验收通过。完整前置已进入当前树时执行：

```bash
python3 scripts/tb07_preflight.py check --level integration
```

该级别核对 A05/B02/B05/B06/B08 交接的 `done/readiness/source_commit`，并重算 B06 验收绑定文件的 SHA-256。缺文件、交接未就绪、验收记录不匹配或源码漂移均返回退出码 `3` 和 `BLOCKED`；不要绕过或删掉检查。

新副本首次安装沿用 B02 唯一入口；已有 `.local` 时严禁再次 `init`：

```bash
id -u
docker version
docker compose version
python3 infra/platform/check_images.py
python3 infra/platform/manage.py init
python3 infra/platform/manage.py check
python3 infra/platform/manage.py pull
python3 infra/platform/manage.py up
python3 infra/platform/manage.py export-ca
python3 infra/platform/manage.py verify
```

`docker version` 必须同时返回 Client/Server，平台身份必须是 Linux/amd64。`init` 生成 `infra/platform/.local`，目录 0700、秘密文件 0600；不得提交、打印或通过聊天传输。开发 CA 只导出公钥证书，不能导出 CA 私钥或用 `-k` 跳过验证。

## 日常启动、停止、健康与日志

```bash
python3 infra/platform/manage.py up
python3 infra/platform/manage.py status
python3 infra/platform/manage.py verify
curl --noproxy '*' --cacert infra/platform/.local/ca.crt https://localhost:8443/api/healthz
python3 infra/platform/manage.py stop
python3 infra/platform/manage.py down
```

`stop` 保留容器和卷；`down` 只移除本项目容器/网络并保留卷。仓库没有删卷/reset 入口。日志使用精确项目入口；报告只保存行数、字节数和摘要，并检查配置秘密值是否出现，不传播原始日志：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_server_rehearsal.py logs \
  --platform-root /opt/luojia/b04-platform \
  --tail 100 \
  --output /opt/luojia/b07-evidence-<date>/logs.json
```

输出必须是新的绝对路径。人工查看原始日志时仍须在服务器私有终端内核对项目并脱敏，不把环境文件或日志原样贴进证据。

维护代理配置后使用 `python3 infra/platform/manage.py reload-proxy`，不能假定普通 `up` 会重新加载绑定文件。健康失败时保持写入口关闭；不要通过开放 Gitea 后端端口绕过代理。

## Runner 身份、固定样例和残留

B05 不提供长期 Runner 注册命令。真实演练由 [runner/actions_suite.py](runner/actions_suite.py) 在受信控制面为每次候选创建 repo-scoped ephemeral Runner，结束后删除服务端身份，并用旧 UUID/Token 再次领取任务必须得到 `unregistered runner`。注册 Token、原生任务 Token 和桥接身份都不得进入作业容器。

服务器复现必须位于已审 `/opt/luojia/b05-demo`，使用私有 venv，并只写新报告文件：

```bash
cd /opt/luojia/b05-demo
.local/venv/bin/python infra/runner/actions_suite.py --report .local/run-<new-id>/actions-report.json
```

套件覆盖成功、故意失败、取消、超时、清理失败及 PR 成功，并验证未知 SHA/篡改工作流在执行前拒绝。报告必须分别保存 `execution`、`cleanup`、`policy_status` 和 `runner_credential_revocation`；原生 Actions 绿勾不是可信 `luojia/ci`。

只读节点预检为 `python3 infra/runner/node_preflight.py`。它要求 Linux root、专用空闲 Docker 环境，不能在开发者 macOS 或平台 daemon 上作为通过证据。受审执行环境的配置和清理入口：

```bash
python3 infra/runner/manage.py check --require-resolved-image
python3 infra/runner/manage.py cleanup
```

`cleanup` 只能清理 B04 精确标签/前缀归属对象。遇到未知身份、残留或清理失败，暂停新作业并保留诊断；禁止广泛 prune、通配删除或删除平台数据卷。

## 维护窗口、备份与空白恢复

以下接口只有 `check --level integration` 通过后才可执行。完整顺序是：关闭 HTTP/SSH/Web/API/merge/import/mirror → 暂停 C04/Runner/扫描回调/定时器 → 等待事务和作业归零 → 生成同一 checkpoint 的维护收据 → 备份 → 读回校验。任何一步失败都保持停写。

```bash
python3 infra/runner/lifecycle.py \
  --config /opt/luojia/b04-demo/infra/runner/controller.json \
  --state /var/lib/luojia-b04-controller pause
python3 scripts/tb06_platform_backup.py plan
python3 scripts/tb06_platform_backup.py backup \
  --maintenance-receipt <private-receipt.json> \
  --output <private-new-checkpoint-dir>
python3 scripts/tb06_recovery.py verify --bundle <private-checkpoint-dir>
```

尖括号是必须替换的操作者输入，不可原样执行。备份秘密包和解密钥匙走独立受控渠道，不放入仓库或验收附件。源平台不会被脚本自动恢复；只有读回、当前 B08 策略和残留均核对后，才分别执行平台 `up` 和 Runner `recover`。

空白恢复必须使用新项目名、新回环端口、新卷和工具刚标记的一小时内空目录：

```bash
python3 scripts/tb06_recovery.py prepare-target --target <empty-private-absolute-target>
python3 scripts/tb06_recovery.py restore \
  --bundle <private-checkpoint-dir> \
  --target <empty-private-absolute-target> \
  --target-id <one-time-target-id>
python3 scripts/tb06_platform_restore.py apply \
  --target <empty-private-absolute-target> \
  --target-id <one-time-target-id> \
  --project <luojia-b06-8hex> \
  --https-port <unused-loopback-port>
```

恢复默认仍锁定全部 writer、队列、Runner、扫描回调和外部出口。不得使用源项目名、8443、源卷或原地址。登录/clone/SHA/tag/ACL/PR/Issue/附件、重启持久化和 B08/SC-09 未复验前不可解锁。

## B08 重同步、升级与回退

重启、恢复、Gitea `admin regenerate hooks` 或升级后都必须在全部写入口关闭时重建并核验平台 hook：

```bash
python3 infra/platform/b08_hooks.py sync --repository-root <gitea-repository-root>
python3 infra/platform/b08_hooks.py verify --repository-root <gitea-repository-root>
```

同步器只针对本次精确仓库临时信任 Git 目录，保留 config 原 UID/GID/权限；失败/超时也恢复文件属性，恢复失败即拒绝成功。不会写入全局 safe.directory 或使用通配信任。此修复复用 PR #37 的 R2（37f1e3d），不包含该 PR 的其余治理改动。

同步成功仍不够：还要对数据库中全部可写普通仓库与 registry 做数量/ID 对账，并复跑干净首写、密钥、大 blob、多 ref、规则缺失/超时和漏装负例。未覆盖入口继续关闭。

升级仅在从已验证 B06 checkpoint 创建的隔离恢复克隆上演练。先冻结新镜像 tag/digest、变更说明、数据库迁移、Gitea hook 模板和 B08/C07 扩展点，再运行健康及固定正反例。数据库一旦迁移，禁止直接换回旧镜像；回退必须把完整旧 checkpoint 恢复到另一个空白项目，重新验证后再决定流量，不覆盖源平台。

本轮升级候选单独记录在 [b07-upgrade-lock.json](platform/b07-upgrade-lock.json)：只允许 Gitea 28.3.0 → 28.4.0、官方 rootless linux/amd64 摘要，PostgreSQL/Caddy 保持原锁。候选摘要来自官方 registry；发布说明和迁移原则见 [28.4.0 官方说明](https://blog.gitea.com/release-of-28.4.0/)及[官方升级指南](https://docs.gitea.com/installation/upgrade-from-gitea/)。这是隔离演练许可，不是生产采用、OCI 发布者签名验证或现役平台升级。

在服务器 root 私有目录执行唯一固定入口（不接收自定义镜像、命令、仓库或 Compose 文件）：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_upgrade_rehearsal.py \
  --d08-root /opt/luojia/d08-18051ca \
  --report /opt/luojia/b07-evidence-<date>/upgrade.json
```

脚本复用 B06 创建受审固定数据、停写并备份；将备份恢复到新项目后只在该副本启动 28.4.0，验证实际版本、账号/仓库/PR/Issue/附件/权限、匿名私库拒绝、旧 Token/Cookie 失效、原生 hook 重生、真实 D08 密钥拒绝、干净提交放行、漏装 hook 拒绝、重启后门禁和未开放入口拒绝。随后停止升级副本，把**同一个升级前 checkpoint**恢复到另一个空白项目，用 28.3.0 重复验证。不会把旧镜像接到迁移后的数据库。最后仅清理本次三个项目、网关、控制器、秘密工作区；原平台不参与升级。

维护和升级入口共用非阻塞锁，拒绝并发操作；SIGINT/SIGTERM 会进入恢复/清理路径。强杀或主机掉电无法保证 finally，必须先检查已预留的报告、精确项目和保留工作区，不得盲目重放或广泛清理。失败即拒绝放行；无法清理时保留恢复配置，不能先删配置再报告“无残留”。

## 单服务器验收编排

先用只读入口核对源码依赖、Docker/Compose 和现役平台。B05 私有 venv 只提供解释器，不修改目录权限：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_server_rehearsal.py inspect \
  --platform-root /opt/luojia/b04-platform \
  --output /opt/luojia/b07-evidence-<date>/inspect.json
```

维护演练短暂停止经校验的现役三服务但保留全部卷，从当前仓库复制唯一 B02 平台目录，使用新随机项目完成 `init/check/pull/up/export-ca/verify/status`、日志检查和 stop/up，只删除新项目的五个精确标签卷，最后在 `finally` 恢复并复验原项目：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_server_rehearsal.py rehearse \
  --platform-root /opt/luojia/b04-platform \
  --allow-maintenance-stop \
  --report /opt/luojia/b07-evidence-<date>/rehearsal.json
```

运行前需创建新的 root 私有报告目录（0700）；例如先将 `<date>` 替换为本次唯一后缀，再运行 `install -d -m 700 /opt/luojia/b07-evidence-<date>`。现役服务通过 `stop/start` 恢复原容器，避免 `up` 重建覆盖现役配置。临时项目在 init 后立即记录身份，安装中途失败也会精确清理；目标报告先预留，输出路径错误不会造成停机。临时安装另复用 B02 的 `verify_runtime.py`，用自己的数据库行和卷文件验证 down/up 后数据仍在。

脚本拒绝相对路径、符号链接平台目录、非 `/opt/luojia/<exact-name>` 目标、非 UID1000/0700 `.local`、非 `luojia-b02-<8hex>` 项目、宽权限 Docker socket、未知卷或残留网络。它不删除现役卷、不执行用户仓库内容，也不提供跨版本摘要。

## 故障处理与精确清理

| 故障 | 失败关闭行为 | 恢复入口 |
| --- | --- | --- |
| Docker/Compose 不可达 | 不启动、不换 daemon | 修复既有 Engine 后重跑预检 |
| 8443 被占用 | 不终止未知进程 | 识别归属；仅空白恢复使用新的回环端口 |
| 平台健康/TLS 失败 | 保持写入口关闭 | 修复具体服务，重跑 `manage.py verify` |
| Runner 离线 | 作业等待/失败，不能伪成功 | 核对专用 daemon、身份和残留后重新运行固定套件 |
| 清理失败/未知残留 | `policy_status=deny`，暂停新作业 | 精确检查 B04 标签/回执，使用受审 `recover` |
| B08 hook/规则缺失或漂移 | 所有正式 ref 拒绝，入口继续关闭 | `sync`、`verify`、全库对账和固定正反例 |
| 备份/读回失败 | 源平台保持停止，不自动开放 | 保留私有 staging，修复后创建新 checkpoint |
| 恢复/升级失败 | 恢复目标停止，源平台不变 | 清理精确临时项目或从同一 checkpoint 重建 |

清理前先记录精确 Compose project、容器/卷/网络 ID 和 B04 owner 标签。允许的自动清理只有现有脚本的精确对象入口；平台数据卷、`.local` 凭据、备份集和正式证据不属于临时清理对象。

## 当前证据入口

当前源码审查、维护演练、升级回退、配置所有权回归和现役平台保持结果，以 [T-B07 证据索引](../docs/acceptance/evidence/T-B07/README.md)为准。原作者报告保留其源码和运行时间，只作历史证据；不能把同版本启停当作不同版本升级，也不能把测试或原生 Actions 绿勾当作可信合并状态。
