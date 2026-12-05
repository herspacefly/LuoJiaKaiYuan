# 核心平台配置与历史受控验收

本目录提供 Gitea、PostgreSQL、Caddy 核心平台。当前模板已由 T-A08 改为开放功能配置，本次进一步取消默认仓库数量限制，并加入一次提交创建/迁移的原生页面增强；配置升级、验证范围与未接线的安全门禁见[仓库创建与迁移](repository-onboarding.md)；2026-11-24 已按用户授权完成该功能的[现役部署及验收](../../docs/acceptance/evidence/repository-onboarding/live-deployment-2026-11-24/README.md)。以下 B02/B03/B08 的受控结果属于各自历史配置，不能当作当前模板或现役部署的安全验收。

B02 历史受控部署：**2026-11-09 已在 Docker Desktop4.98.0 / Engine29.9.2 / Compose5.6.1 上重新部署验证，三个服务健康，维护入口为 `https://localhost:8443/`。** HTTPS、业务库登录/越权拒绝、停止启动及 down/up 临时数据保留均已通过，见[运行证据](../../docs/acceptance/evidence/T-B02/runtime.json)。原生登录/退出、账号/只读 Token 和隔离临时实例 SSH 鉴权已验证；主实例 SSH 和仓库写入口保持关闭。B02原任务范围已完成，受控基线及保留风险见[ADR-0003](../../docs/decisions/0003-b02-controlled-baseline.md)。非作者AI已完成平台/安全技术复核；完整OCI发布者链、生产依赖/许可审核和跨机仍未通过，不冒签C/D人类意见。

T-B03 另提供[一次性核心协作验收 profile](collaboration.md)：在随机项目、随机回环端口和一次性账号/仓库中验证五类角色、HTTPS/SSH clone/push、分支/tag、Issue/PR/组织、保护分支、Squash 与服务端 SSH 签名，结束后删除本次容器、网络、卷和凭据工作区。它不修改上面的 B02 主实例，也不开放主实例写入口；可信状态来源、候选绑定、最终 ref 和所有写入口的统一接收门禁仍留给 T-C08/T-C07/T-B08。

T-B08 另提供[固定无害接收保护演示](receive-protection.md)：全局双 hook、D08 扫描绑定及默认拒绝的 Caddy 入口。未覆盖的新库初始化、fork、模板、tag/Release 等写入保持关闭；原 B02 主实例仍为维护状态。实测与评审见 [B08 证据](../../docs/acceptance/evidence/T-B08/README.md)。

## 文件与工具

| 文件 | 用途 |
| --- | --- |
| [compose.yaml](compose.yaml) | 三个可信平台服务、独立命名卷、内部网络、健康检查及资源限制 |
| [images.lock.json](images.lock.json) / [check_images.py](check_images.py) | 官方 tag、index/amd64 摘要及可复跑核对；漂移、缺失或失败非零退出，不自动改锁 |
| [gitea.app.ini](gitea.app.ini) / [Caddyfile](Caddyfile) | 无真实凭据的模板、关闭入口和维护读路径 |
| [postgres-init.sh](postgres-init.sh) | 空数据卷首次创建两个独立业务角色/库；不修改 Gitea 内部表 |
| [repository_onboarding.py](repository_onboarding.py) / [repository-onboarding.md](repository-onboarding.md) | 既有配置准备、账号限额归一、一次提交创建/迁移及验证边界 |
| [manage.py](manage.py) | 初始化、配置检查、拉取、启停、状态、导出 CA 和 HTTPS/关闭入口验证 |
| [verify_runtime.py](verify_runtime.py) | 临时数据、跨库/错误密码反例、停止重建后持久化及自身标记清理 |
| [onboard.py](onboard.py) / [onboarding.md](onboarding.md) | 正式 CLI 创建本机账号、最小 Token、可重复执行交接与 C/D 连接清单 |
| [verify_session.py](verify_session.py) | 真实同源登录/退出、错误密码/跨站拒绝与旧 Cookie 失效 |
| [verify_ssh.py](verify_ssh.py) | 独立临时项目的真实 SSH 成功及错误客户端/服务端密钥反例 |
| [collaboration-policy.json](collaboration-policy.json) / [verify_collaboration.py](verify_collaboration.py) | T-B03 五角色、仓库协作、保护分支、Squash 签名的策略与一次性真实探针 |
| [collaboration.md](collaboration.md) | T-B03 设置、运行、证据和安全边界 |
| [collect_supply_chain.py](collect_supply_chain.py) / [verify_caddy_release.py](verify_caddy_release.py) | 只读收集依赖/许可/SBOM 与验证 Caddy 发布归档签名；不执行仓库代码 |
| `test_*.py` | 平台单元/协议替身测试，当前 135 项；不联系服务或启动容器 |
| [b08.Caddyfile](b08.Caddyfile) / [b08_hooks.py](b08_hooks.py) / [b08_admission.py](b08_admission.py) | B08 固定演示入口、完整 hook 调用链核验及整批扫描准入 |
| [verify_b08_receive.py](verify_b08_receive.py) / [receive-protection.md](receive-protection.md) | B08 独立临时实例的真实正反例、维护恢复与操作边界 |
| [b06-policy.json](b06-policy.json) / [b06-restore.override.json](b06-restore.override.json) / [backup-recovery.md](backup-recovery.md) | B06 持久对象/排除项、受限恢复资源与一致备份/空白恢复手册 |
| [check_proxy.py](check_proxy.py) / [tools.lock.json](tools.lock.json) | 锁定原生 Caddy、Cosign、Go 元数据与静态 Compose 工具；真实 Caddy/TLS 使用合成上游，均独立于 Docker Engine |
| [landing_data.py](landing_data.py) / [luojia-landing-data.service](luojia-landing-data.service) / [luojia-landing-data.timer](luojia-landing-data.timer) | 只读本机 Gitea 数据库，生成匿名首页公开快照（近期仓库、Star 榜、发行版下载、聚合数量），每 5 分钟刷新 |

脚本只依赖 Python 标准库，无需 `pip install`。真实部署要求 Python 3.12、Linux/amd64 Docker Engine 和 Compose 插件。候选补丁推荐仍为 Engine 29.9.3 / Compose 5.7.0；用户明确要求使用现有 29.9.2，本轮已验证 Engine 29.9.2 / API 1.56 / Compose 5.6.1 的受控维护部署。`pull/up` 接受稳定 Engine ≥29.9.2，并检查 Linux/amd64、API ≥1.44、CPU/内存/PID 限制、seccomp 和 Swarm 未启用；拒绝缺能力、未知/预发布版本和旧版本。版本适用性及授权边界见[复核](../../docs/acceptance/evidence/T-B02/docker-version-assessment.md)，不扩大为生产、用户构建或 CI 的安全认可；本任务没有升级 Desktop 或安装第二套 Engine。

## 首页公开快照

现役站点设置 `[service] REQUIRE_SIGNIN_VIEW = true`，匿名浏览器不能调用 Gitea 的 `/api/v1/repos/search`。首页的“近期推荐项目”“收藏量排行”“发行版下载”因此读取一个公开静态快照 `public/assets/app/landing.json`，由 `landing_data.py` 只读本机 Gitea 数据库生成。

安装（路径按实际部署替换）：

```sh
install -m 755 landing_data.py /usr/local/lib/luojia/landing_data.py
install -m 644 luojia-landing-data.service /etc/systemd/system/
install -m 644 luojia-landing-data.timer /etc/systemd/system/
# 修改 service 中的 LUOJIA_LANDING_OUTPUT 为实际 custom/public/assets/app/landing.json
systemctl daemon-reload
systemctl enable --now luojia-landing-data.timer
/usr/bin/python3 /usr/local/lib/luojia/landing_data.py "$LUOJIA_LANDING_OUTPUT"
```

快照只包含公开、未归档仓库的 ID、`owner/name`、简介、Star/Fork 数、更新时间、发行版附件下载汇总，以及公开仓库/账号/组织数量；不包含私有仓库、邮箱、令牌或用户资料。脚本依赖本机 `docker exec` 访问 PostgreSQL（Gitea 库的 `gitea` 角色），以 root 运行；不要把它改成对公网暴露的接口。

## 镜像、资源与网络

| 服务 | 候选版本 / 官方源 | 进程与存储 |
| --- | --- | --- |
| `gitea` | `docker.gitea.com/gitea:28.3.0-rootless` | UID/GID 1000；数据与配置分卷 |
| `postgres` | `docker.io/library/postgres:17.11-bookworm` | UID/GID 1000；PGDATA 子目录 `pgdata` |
| `caddy` | `docker.io/library/caddy:2.11.9` | 默认镜像用户、删除全部 capabilities；连接 `ingress`、`edge` |

启动使用 [锁文件](images.lock.json)的 `linux/amd64` digest。[本次查询](../../docs/acceptance/evidence/T-B02/images.json)仅证明官方 tag/index/amd64 描述符匹配，不能证明签名可信、SBOM/完整依赖许可已审或无漏洞；本机三组件采用范围见 ADR-0003，其他组件与生产采用未冻结。配置依据：[Gitea rootless](https://docs.gitea.com/installation/install-with-docker-rootless/)、[Gitea 配置](https://docs.gitea.com/administration/config-cheat-sheet/)、[PostgreSQL 官方镜像](https://hub.docker.com/_/postgres)、[Caddy 匹配规则](https://caddyserver.com/docs/caddyfile/matchers)。

Compose 限制 Gitea 2 CPU/2 GiB、PG 1 CPU/1 GiB、Caddy 0.5 CPU/256 MiB，另有限进程数、临时目录和日志轮转；这是维护测试配置，未压测。完整平台预算仍为 [B01 的 4 vCPU/8 GiB/160 GiB](../../docs/architecture/system.md)，执行节点另算。B02 Compose 不部署 Runner、扫描或集成服务；B08 独立演示由可信控制器消费现有 D08 扫描，不证明磁盘硬配额和独立执行隔离。启动前核实 Docker 数据盘真实余量及端口归属。

当前 Compose 发布代理 HTTPS 端口，默认绑定 `0.0.0.0:8443`；部署可用独立端口，实际暴露范围须现场核对。Gitea `3000`、PG `5432` 不发布宿主端口；`edge`/`data` 为内部网络，代理不接 `data`。代理和 Gitea 加入项目自有的非内部 `ingress` 网络，以便 Gitea 拉取公网迁移源；PostgreSQL 仅接内部 `data`。这不是独立出站防火墙，迁移地址仍须由 Gitea 原生 SSRF 策略、TLS 验证与后续安全门禁保护。B02 历史部署使用回环地址、停用 SSH 和关闭写入口，见[当时部署清单](../../docs/acceptance/evidence/T-B02/deployment.json)；不能用该记录证明当前开放模板已验收。没有宿主 Docker socket 或特权容器。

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

`init` 生成 `infra/platform/.local/`、`secrets/`，目录 0700、文件 0600，根 `.gitignore` 已覆盖。七项随机秘密为 `postgres_admin_password`、`gitea_db_password`、`integration_db_password`、`gitea_secret_key`、`gitea_internal_token`、`oauth2_jwt_secret`、`lfs_jwt_secret`，相互独立。PG 从文件注入，Gitea 使用本地渲染 `app.ini` 和 URI 秘密文件；`.local/platform.env` 仅含项目名、URL/端口和镜像引用，也保护为 0600。

`init` 拒绝覆盖已有目录；不要打印、提交或截图秘密和 `.local/app.ini`。不要删除 `.local` 重来：数据库卷密码会失配，丢失 Gitea 密钥可能破坏已加密数据。不要在有数据时随意轮换凭据。Compose secrets 是文件注入，不自动提供加密保管。

`check_proxy.py --install-tool` 只下载锁定的官方 Caddy 2.11.9 资产到被忽略 `.local/tools/`，核对官方发布包 SHA512 及本地二进制 SHA256，不运行安装脚本。随后在临时回环端口以真实原生 Caddy 做配置校验、TLS、27 条路径/来源正反例及不受信 CA 拒绝测试，上游是 Python 合成 HTTP 服务；结束停止本次进程，诊断与临时 CA 留在 `.local/proxy-check-*`。本次 [proxy.json](../../docs/acceptance/evidence/T-B02/proxy.json)为 `protocol_double: PASS`，不依赖旧 Engine，也不证明 Gitea/PG/Compose 已部署；原生 Caddy 与部署二进制的发布者签名已实测通过，见 [caddy-signature.json](../../docs/acceptance/evidence/T-B02/caddy-signature.json)；不覆盖 OCI 镜像/OS 层。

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

`verify_runtime.py` 仅在本项目维护测试实例运行：检查 HTTPS/版本/关闭入口，测试两业务角色登录和跨库/错误密码拒绝，创建随机 `b02_...` 临时表及 Gitea 卷文件，执行 `down/up` 后核对保留，最后仅清理自身标记。数据库反例必须取得 psql 连接失败退出码及匹配目标库/账号的 PostgreSQL 拒绝诊断，之后复验业务登录；Docker 断连、缺命令和其他连接故障不算拒绝通过。错误 CA 反例也必须取得证书验证错误，普通断连不算通过。前置不可用记 `BLOCKED`，进入验证后失败记 `FAIL`，清理残留始终非零报告。它会短暂中断本实例，已有联调使用者时先协调。它不创建真实仓库、不执行上传代码，只验证临时 DB 数据及 Gitea 文件持久化，不是账号/仓库全流程或 B06 空白恢复。本轮真实结果为 `PASS`；探针同时读取实际 Engine 容器配置，检查镜像、健康、权限、CPU/内存/PID 限额、网络及回环端口，并核对实际挂载/卷和网络owner/Internal/tmpfs/namespace，避免将仅配置存在当作生效。

## 维护白名单与 C/D 对接

本节记录 B02/B08 历史受控配置，不是当前开放功能模板。当前 LFS 开发模板已经启用 Gitea 原生 LFS：对象保存在 `gitea_data` 卷的 `/var/lib/gitea/data/lfs`，单文件硬上限为 100,000,000 字节，LFS JWT 使用独立秘密文件，纯 SSH LFS 保持关闭。现役服务器尚未应用本分支配置；不能把模板变更写成已部署。

现有私有配置升级前先生成一份不改源文件的准备包：

```bash
python3 infra/platform/lfs_upgrade.py \
  --config /path/to/private/app.ini \
  --output /secure/new-lfs-preparation
```

输入 `app.ini` 必须是当前身份或 root 所有的私有普通文件（0600），输出目录必须尚不存在。工具只生成 `app.ini.before`、候选 `app.ini`、独立的 `lfs_jwt_secret` 和不含秘密内容的 `receipt.json`，全部为 0600；不会连接 Docker、重启服务或修改生产配置。部署时仍需先按服务器约定核对现役路径并备份，再把候选配置和密钥接入 Compose；不能在当前步骤直接覆盖线上文件。

代理允许 GET/HEAD 的 `/`、`/api/v1/version`、`/api/healthz`、`/api/v1/user`、`/user/login` 及受限静态资源；检查原始 URI。仅额外开放精确同源登录 POST，及带浏览器同源 Fetch Metadata 的原生退出 GET。其他方法/未知路径/查询和编码变体默认403。登录、错误密码、跨站拒绝、退出后旧 Cookie 失效已通过真实 HTTP 测试，不将 Token API 的401混同网页会话无效。仓库创建/导入/fork/编辑/合并、上传、Git HTTP/SSH、注册、Webhook、OAuth2、Actions、Packages、LFS、附件和镜像继续关闭。

[账号与接入指南](onboarding.md)提供三种本机测试账号、仅 C/D 非管理员 `read:user` Token、CA 指纹、注入文件与真实响应。`onboard.py` 重跑不重置秘密，已在平台重建后验证凭据字节/ID不变且 Token 仍有效。管理员只供本机运维，不生成管理员 Token，也未开放管理 UI。C 的内部业务库使用 `integration` 角色，与 Gitea DB 分离；不能将密码或管理员材料给 D/worker。

`manage.py reload-proxy` 明确只重建 Caddy；普通 `up` 不保证重新读取绑定配置的内容。`verify_ssh.py` 在独立临时实例验证正确密钥、错误客户端密钥和错误服务端公钥，清理仅限该随机项目。正式平台 SSH 仍关闭；仓库 clone/push/权限演示交由 B03，完整接收/最终 ref 安全链交 C07/B08，不以这些下游任务倒置阻塞 B02 的传输验证。

当前仅本机回环 URL，未验证第二台电脑；隧道模板在接入指南，不能当跨机验收。OAuth/Webhook、五类仓库角色与独立执行区属于对应后续任务，不伪造凭据或资源。模型默认不接入、不外发、无调用预算。

## 供应链材料复跑

```bash
python3 infra/platform/collect_supply_chain.py --install-go --report docs/acceptance/evidence/T-B02/supply-chain.json
python3 infra/platform/verify_caddy_release.py --install-tool --report docs/acceptance/evidence/T-B02/caddy-signature.json
```

Go 仅用于已部署 ELF 的构建元数据及公开模块下载，Cosign 用于 Caddy 官方归档签名；均锁定官方工具摘要，安装在忽略目录，不构建或运行模块源码。公开模块经 sum.golang.org 和二进制内记录的 h1 双重校验，仅从压缩包读取许可。模块缓存可能占用数 GiB，不随提交分发。模块下载失败或许可缺失使采集命令非零；签名脚本要求指定发布者、OIDC issuer、透明日志，错误发布者及篡改反例必须取得明确验签拒绝，断网不能当反例通过。

本轮采集 Gitea457、PostgreSQL144、Caddy179条组件，332个唯一 Go 模块许可材料无遗漏；PG/Caddy 从锁定 index 读取的 SPDX SBOM/Provenance 已核对各层 digest 及 subject。它们尚未证明发布者签名或完整文件级许可义务。Gitea 发布者 SBOM 未返回；有本机包/Go/内嵌前端清单。完整 OCI 镜像可信发布者签名未建立，不能用应用二进制签名、官方域名或摘要匹配替代。采集 `collection_result=PASS` 与完整供应链 `acceptance_result=BLOCKED` 保持分开；B02本机范围的采用与结项不把后者改为PASS；[本机完成清单](../../docs/acceptance/evidence/T-B02/local-completion.md)列明剩余条件。

## 数据、故障和后续维护

命名卷由随机项目名前缀隔离：`postgres_data` 保存两个 DB，`gitea_data` 保存 Git/应用数据，`gitea_config` 保存配置目录，`caddy_data` 保存开发 CA 私钥/证书，`caddy_config` 保存代理状态。`app.ini` 为配置目录内单独只读挂载。卷和 `.local` 均按秘密/数据资产管理，不给 worker CA 私钥或平台密钥。

T-B06 已提供[一致备份与空白恢复工具/手册](backup-recovery.md)：同一停写 checkpoint 的 PG 逻辑转储、Git/配置/必要密钥分包、逐成员校验、新项目/新卷锁定恢复，以及 B04 Runner 暂停/精确残留回收。真实恢复结果、RPO/RTO 和独立评审以 T-B06 证据为准；工具存在或仅生成压缩包不等于 AC-RECOVERY 通过。B07 升级回退仍未实现；有 DB 迁移时回退须恢复整组匹配备份，不能只切旧镜像。

配置、Engine、镜像、TLS 或 DB 失败保留非零状态；不删测试、关校验、换不明镜像站或开放写入口绕过。工具故障按 [开发指南](../../docs/onboarding/development.md)检查现有 Desktop/WSL 集成；共享工具升级/重启先协调其他工作负载，不 factory reset 或清卷。实际交接状态见 [T-B02 执行记录](../../docs/planning/ai-handoffs/T-B02/PROGRESS.md)。
