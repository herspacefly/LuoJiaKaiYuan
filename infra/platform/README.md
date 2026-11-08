# T-B02 受控核心平台

本目录提供 Gitea、PostgreSQL、Caddy 的受控核心平台。**2026-11-08 已在现有 Docker Engine 29.9.2 / Compose 5.6.1 上真实部署，三个服务健康，维护入口为 `https://localhost:8443/`。** HTTPS、业务库登录/越权拒绝、停止启动及 down/up 临时数据保留均已通过，见[运行证据](../../docs/acceptance/evidence/T-B02/runtime.json)。SSH 和未覆盖写入口保持关闭；正式采用、镜像签名/SBOM 审核及独立领域评审仍未完成，不把本地维护部署记为整个 T-B02 验收 Done。

## 文件与工具

| 文件 | 用途 |
| --- | --- |
| [compose.yaml](compose.yaml) | 三个可信平台服务、独立命名卷、内部网络、健康检查及资源限制 |
| [images.lock.json](images.lock.json) / [check_images.py](check_images.py) | 官方 tag、index/amd64 摘要及可复跑核对；漂移、缺失或失败非零退出，不自动改锁 |
| [gitea.app.ini](gitea.app.ini) / [Caddyfile](Caddyfile) | 无真实凭据的模板、关闭入口和维护读路径 |
| [postgres-init.sh](postgres-init.sh) | 空数据卷首次创建两个独立业务角色/库；不修改 Gitea 内部表 |
| [manage.py](manage.py) | 初始化、配置检查、拉取、启停、状态、导出 CA 和 HTTPS/关闭入口验证 |
| [verify_runtime.py](verify_runtime.py) | 临时数据、跨库/错误密码反例、停止重建后持久化及自身标记清理 |
| [test_platform.py](test_platform.py) | 可信合成输入与协议替身测试，不联系服务或启动容器 |
| [check_proxy.py](check_proxy.py) / [tools.lock.json](tools.lock.json) | 锁定原生 Caddy 和静态 Compose 工具；真实 Caddy/TLS 使用合成上游，均独立于 Docker Engine |

脚本只依赖 Python 标准库，无需 `pip install`。真实部署要求 Python 3.12、Linux/amd64 Docker Engine 和 Compose 插件。候选补丁推荐仍为 Engine 29.9.3 / Compose 5.7.0；用户明确要求使用现有 29.9.2，本轮已验证 Engine 29.9.2 / API 1.56 / Compose 5.6.1 的受控维护部署。`pull/up` 接受稳定 Engine ≥29.9.2，并检查 Linux/amd64、API ≥1.44、CPU/内存/PID 限制、seccomp 和 Swarm 未启用；拒绝缺能力、未知/预发布版本和旧版本。版本适用性及授权边界见[复核](../../docs/acceptance/evidence/T-B02/docker-version-assessment.md)，不扩大为生产、用户构建或 CI 的安全认可；本任务没有升级 Desktop 或安装第二套 Engine。

## 镜像、资源与网络

| 服务 | 候选版本 / 官方源 | 进程与存储 |
| --- | --- | --- |
| `gitea` | `docker.gitea.com/gitea:28.3.0-rootless` | UID/GID 1000；数据与配置分卷 |
| `postgres` | `docker.io/library/postgres:17.11-bookworm` | UID/GID 1000；PGDATA 子目录 `pgdata` |
| `caddy` | `docker.io/library/caddy:2.11.9` | 默认镜像用户、删除全部 capabilities；连接 `ingress`、`edge` |

启动使用 [锁文件](images.lock.json)的 `linux/amd64` digest。[本次查询](../../docs/acceptance/evidence/T-B02/images.json)仅证明官方 tag/index/amd64 描述符匹配，不能证明签名可信、SBOM/完整依赖许可已审或无漏洞；正式核心采用仍 pending。配置依据：[Gitea rootless](https://docs.gitea.com/installation/install-with-docker-rootless/)、[Gitea 配置](https://docs.gitea.com/administration/config-cheat-sheet/)、[PostgreSQL 官方镜像](https://hub.docker.com/_/postgres)、[Caddy 匹配规则](https://caddyserver.com/docs/caddyfile/matchers)。

Compose 限制 Gitea 2 CPU/2 GiB、PG 1 CPU/1 GiB、Caddy 0.5 CPU/256 MiB，另有限进程数、临时目录和日志轮转；这是维护测试配置，未压测。完整平台预算仍为 [B01 的 4 vCPU/8 GiB/160 GiB](../../docs/architecture/system.md)，执行节点另算。本目录不部署 Runner、扫描或集成服务，不证明磁盘硬配额和独立执行隔离。启动前核实 Docker 数据盘真实余量及端口归属。

唯一发布地址为 `127.0.0.1:8443`，外部 URL 固定 `https://localhost:8443/`。Gitea `3000`、PG `5432` 不发布宿主端口；`edge`/`data` 均为内部网络，代理不接 `data`。只有代理加入非内部 `ingress` bridge，以支持回环端口发布；Gitea/PG 不加入该网。代理因此具备普通 bridge 的出口能力，本配置未提供独立出站防火墙，不能宣称代理出站已强制封锁。实际网络归属和唯一发布端口已核对，见[部署清单](../../docs/acceptance/evidence/T-B02/deployment.json)。SSH `2222` 未发布，Gitea SSH 服务停用。没有宿主 Docker socket、特权容器或管理 Token 便利通道。

## 初始化与凭据

以下命令从仓库根执行；已有 `.local` 时直接复用，**只在新副本首次运行 `init`**：

```bash
id -u
docker --version
docker compose version
docker version
python3 infra/platform/check_images.py
python3 infra/platform/manage.py init
python3 infra/platform/manage.py check
python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
python3 infra/platform/check_proxy.py --install-tool --report docs/acceptance/evidence/T-B02/proxy.json
```

Desktop/WSL 集成不可用时，可只安装官方锁定的独立 Compose 二进制做静态检查，不安装 Engine。先完成 `init`；仅在工具尚不存在时执行下载段，已存在则直接运行检查命令。摘要来自官方发布资产，运行前还会与 `tools.lock.json` 再比对；这不代表签名验真已通过。

```bash
(
  set -eu
  task_compose=infra/platform/.local/tools/docker-compose
  mkdir -p -m 700 infra/platform/.local/tools
  test ! -e "$task_compose"
  test ! -L "$task_compose"
  curl --fail --location --max-time 60 \
    https://github.com/docker/compose/releases/download/v5.7.0/docker-compose-linux-x86_64 \
    --output "$task_compose"
  printf '%s  %s\n' 7758048ad38e580f22559603312874fec8bb638d021a9e64182385fc17cc12a2 "$task_compose" | sha256sum --check
  chmod 700 "$task_compose"
)
python3 infra/platform/manage.py check --standalone-compose
python3 docs/acceptance/evidence/T-B02/collect_checks.py --standalone-compose
```

`--standalone-compose` 只允许 `check`，不能用于拉取、启动、停止或运行探针。检查真实 Compose 模型和本地凭据/关闭入口配置；只读根、capabilities、权限提升、资源限额、非 root 身份、回环端口及任务专属内部网络/卷发生漂移时拒绝。它没有运行 Gitea/PG，也不解除 Engine 门禁。

候选要求宿主 UID 1000，以便 Gitea/PG 读取 0600 秘密文件。其他 UID 被拒绝，由 B 修正并验证映射，不改为 0644/777。PostgreSQL 官方镜像支持任意非 root UID，使用 `PGDATA=/var/lib/postgresql/data/pgdata`；该映射已通过真实首次初始化、数据库认证和重建持久化验证。

`init` 生成 `infra/platform/.local/`、`secrets/`，目录 0700、文件 0600，根 `.gitignore` 已覆盖。六项随机秘密为 `postgres_admin_password`、`gitea_db_password`、`integration_db_password`、`gitea_secret_key`、`gitea_internal_token`、`oauth2_jwt_secret`，相互独立。PG 从文件注入，Gitea 使用本地渲染 `app.ini` 和 URI 秘密文件；`.local/platform.env` 仅含项目名、URL/端口和镜像引用，也保护为 0600。

`init` 拒绝覆盖已有目录；不要打印、提交或截图秘密和 `.local/app.ini`。不要删除 `.local` 重来：数据库卷密码会失配，丢失 Gitea 密钥可能破坏已加密数据。不要在有数据时随意轮换凭据。Compose secrets 是文件注入，不自动提供加密保管。

`check_proxy.py --install-tool` 只下载锁定的官方 Caddy 2.11.9 资产到被忽略 `.local/tools/`，核对官方发布包 SHA512 及本地二进制 SHA256，不运行安装脚本。随后在临时回环端口以真实原生 Caddy 做配置校验、TLS、13 条正反路径及不受信 CA 拒绝测试，上游是 Python 合成 HTTP 服务；结束停止本次进程，诊断与临时 CA 留在 `.local/proxy-check-*`。本次 [proxy.json](../../docs/acceptance/evidence/T-B02/proxy.json)为 `protocol_double: PASS`，不依赖旧 Engine，也不证明 Gitea/PG/Compose 已部署；工具签名验真仍 `NOT_RUN`。

## 启动、验证和停止

在现有 Desktop 已启动、当前 Ubuntu 的 WSL integration 已开启，且 Engine/Compose 经补丁和供应链复核的测试主机上执行。先复查 `docker version` 的 Client/Server、Linux/amd64 和运行能力。以下是真实操作入口；本次实际运行结果见 runtime.json 和 lifecycle-commands.json，`down` 为按需停止，当前交付保留服务运行：

```bash
python3 infra/platform/manage.py pull
python3 infra/platform/manage.py up
python3 infra/platform/manage.py status
python3 infra/platform/manage.py export-ca
curl --noproxy '*' --cacert infra/platform/.local/ca.crt https://localhost:8443/api/healthz
python3 infra/platform/manage.py verify
python3 infra/platform/verify_runtime.py --report docs/acceptance/evidence/T-B02/runtime.json
python3 infra/platform/manage.py stop
python3 infra/platform/manage.py up
python3 infra/platform/manage.py down
```

`up` 执行 `docker compose up -d --wait --wait-timeout 180`。PG 健康检查要求两个库可查询；Gitea 检查 `/api/healthz`；Caddy 容器回环健康端点继续访问 Gitea。项目名由初始化随机生成并保存在 `.local/platform.env`，命令固定该项目。服务不随 Engine 自动重启，需要时重新 `up`。`stop` 保留容器和卷，`down` 移除本项目容器/网络并保留全部卷，后续 `up` 复用数据。没有删卷/reset 入口，不运行 `down -v` 或清盘。

Caddy 使用持久化的内部开发 CA。`export-ca` 仅将公开根证书导出到 `.local/ca.crt`，不安装系统信任、不导出私钥。`verify` 使用该 CA 验证证书链/主机名和真实 Gitea 版本，并检查不信任 CA 时失败，不用 `-k`。浏览器信任方式由操作者明确选择；当前没有公共域名/公网证书或生产 TLS 验收。

`verify_runtime.py` 仅在本项目维护测试实例运行：检查 HTTPS/版本/关闭入口，测试两业务角色登录和跨库/错误密码拒绝，创建随机 `b02_...` 临时表及 Gitea 卷文件，执行 `down/up` 后核对保留，最后仅清理自身标记。数据库反例必须取得 psql 连接失败退出码及匹配目标库/账号的 PostgreSQL 拒绝诊断，之后复验业务登录；Docker 断连、缺命令和其他连接故障不算拒绝通过。错误 CA 反例也必须取得证书验证错误，普通断连不算通过。前置不可用记 `BLOCKED`，进入验证后失败记 `FAIL`，清理残留始终非零报告。它会短暂中断本实例，已有联调使用者时先协调。它不创建真实仓库、不执行上传代码，只验证临时 DB 数据及 Gitea 文件持久化，不是账号/仓库全流程或 B06 空白恢复。本轮真实结果为 `PASS`；探针同时读取实际 Engine 容器配置，检查镜像、健康、权限、CPU/内存/PID 限额、网络及回环端口，避免将仅配置存在当作生效。

## 维护白名单与 C/D 对接

代理仅允许 GET/HEAD 的 `/`、`/api/v1/version`、`/api/healthz`、`/user/login` 及受限 `/assets/...`，检查原始 URI；未知路径、编码/目录变体及写方法默认 403。登录页面可看，登录 POST、注册、仓库创建/导入/fork/编辑/合并、上传、Git HTTP/SSH、Webhook、OAuth2、Actions、Packages、LFS、附件和镜像均关闭。没有默认管理员或已发放测试账号；不能用管理员或直连内网绕过。**SSH 关闭是维护状态，成功 SSH clone/push 验收仍 `NOT_RUN`。**

C/D 在各自独立 clone 中取得同一 SHA 配置/锁文件，本地生成自己的凭据。`localhost` 仅指各自电脑；当前没有跨机实例、测试角色/账号、OAuth client、Webhook HMAC、可写 API 或独立执行资源。C 的未来集成服务使用 `integration` 库/角色，密码仅在各自 `.local/secrets/integration_db_password`；只向获准内部服务注入，不能读写 Gitea 表或公开 PG。

真实联调由 B 另交 URL/端口、网络范围、SHA/版本、测试角色、凭据注入位置、数据归属和重置约定。B04 证明独立执行隔离，C07/B08 证明接收/最终 ref 及全写入口控制，相关领域与安全评审完成后再决定开放；本任务不实现后续功能。模型默认不接入、不外发、无调用预算。

## 数据、故障和后续维护

命名卷由随机项目名前缀隔离：`postgres_data` 保存两个 DB，`gitea_data` 保存 Git/应用数据，`gitea_config` 保存配置目录，`caddy_data` 保存开发 CA 私钥/证书，`caddy_config` 保存代理状态。`app.ini` 为配置目录内单独只读挂载。卷和 `.local` 均按秘密/数据资产管理，不给 worker CA 私钥或平台密钥。

本次没有 B06 一致备份/空白恢复或 B07 升级回退实现。后续先停止全部写者，按同一 checkpoint 保存 DB/Git/附件/配置/密钥与摘要，在独立空白目标恢复并验证 ACL、refs 和接收/合并策略。升级先审公告、SBOM/签名和新 digest，在恢复克隆演练；有 DB 迁移时回退须恢复整组匹配备份，不能只切旧镜像。当前没有可复用的已验备份，不声称 RPO/RTO 达标，见 [B01 设计](../../docs/architecture/system.md)。

配置、Engine、镜像、TLS 或 DB 失败保留非零状态；不删测试、关校验、换不明镜像站或开放写入口绕过。工具故障按 [开发指南](../../docs/onboarding/development.md)检查现有 Desktop/WSL 集成；共享工具升级/重启先协调其他工作负载，不 factory reset 或清卷。实际交接状态见 [T-B02 执行记录](../../docs/planning/ai-handoffs/T-B02/PROGRESS.md)。
