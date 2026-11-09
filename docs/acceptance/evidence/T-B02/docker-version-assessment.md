# B02 Docker 版本要求复核

2026-11-08，Asia/Shanghai。范围为当前 PR #15 的受控 Gitea/PG/Caddy 平台，不涉及 Runner、用户构建、扫描或生产部署。

**结论：没有找到 B02 功能必须依赖 Engine 29.9.3 的证据。现有版本拒绝来自 `manage.py require_engine()` 的候选安全版本硬比较，不是启动后发现的兼容错误。** B01/A03 将 29.9.3 列为含安全修复的实验候选，并未证明它是最低可运行版本；本次不应把“候选版本”直接转述为“必须升级才能做本任务”。

用户随后明确说明“现在可以直接在 Ubuntu 里用 Docker Engine **29.9.2** 继续处理原任务”，要求先直接尝试。现已实查 Engine/CLI 29.9.2、API 1.56、Compose 5.6.1、containerd 2.4.2、runc 1.5.2；Swarm inactive，CPU/内存/PID 限制及 seccomp 可用。**Gitea/PG/Caddy 的真实启动、HTTPS/关闭入口、数据库正反例和 down/up 临时数据保留均已通过。** 这次运行证明 29.9.3 不是这些 B02 功能的必要前置。

按本次明确授权，`require_engine()` 改为接受稳定 Engine ≥29.9.2，并检查平台/API、运行时资源能力、seccomp、Swarm 未启用及前后 Engine 版本一致；缺失能力、旧/预发布版本仍非零拒绝。Compose/凭据/最小权限/关闭入口检查不变；新增实际容器参数与端口检查，避免配置与生效状态不一致。29.9.3 仍为补丁推荐，**29.9.2 的许可只覆盖本次关闭用户写入、不接构建/CI/扫描的本地维护验证**，不是生产或不可信作业的安全豁免。原始核心采用、供应链和独立领域评审仍 pending；本轮未升级、重启 Desktop 或改变 daemon 设置。

## 功能与门槛来源

| 对象 | 本次查到的事实 | 可以得出的结论 |
| --- | --- | --- |
| Compose | 仅 image/digest、代理专属入口 bridge 与内部网络、命名卷、文件秘密、健康检查、只读根、capabilities/security_opt 和资源限额；无 build、Swarm/overlay、Runner 或宿主 socket | 没有发现依赖 29.9.3 新功能的配置项 |
| 启动入口 | `require_engine()` 在 Compose 启动前直接比较版本；原 PR 因 29.9.2 小于 29.9.3 被拒绝；现按明确授权和能力检查修订 | 真实维护部署在 29.9.2 已通过 |
| 候选文件 | `docs/architecture/system.md` 与 ADR-0001 明确写候选、尚未冻结；选择理由是包含安全补丁 | 候选版本仍值得推荐，但不足以证明功能最低版本 |
| 独立静态验证 | 官方摘要锁定的 Compose 5.7.0 对实际配置和秘密权限/关闭入口检查通过，未连接 Engine | 静态配置可独立验证；不证明任何 Engine 的运行兼容性 |
| Docker API | 官方说明客户端和服务端会协商共同 API，只有使用新增功能时才需要对应能力；本机 Server29.9.2/API1.56 已读到 | 应核对能力与实际运行结果，不能仅靠候选补丁号作兼容结论 |

API 依据：[Docker Engine API 与版本协商](https://docs.docker.com/reference/api/engine/)。端口安全有实际的版本关联：Docker 官方说明 28.0.0 之前的 localhost 发布端口可能被同二层网络主机访问，见[端口发布文档](https://docs.docker.com/engine/network/port-publishing/)。因此本次结论也不表示可以任意退回旧版本。

## 29.9.3 补丁的适用范围

按 [Docker 官方 29.9.3 发布说明](https://docs.docker.com/engine/release-notes/29/#2993)逐项核对。下表为源码/配置与公告的适用性分析，未执行漏洞利用，也不替代实际 Engine、镜像依赖和安全领域验收。

| 修复 | 上游前提 | 对本任务的判断 |
| --- | --- | --- |
| 两项 BuildKit 问题 | 特定 Git 构建定义，或不可信客户端可调用 BuildKit 控制 API | 当前 Compose 无 build，不接用户构建/CI、不向服务挂 socket；未发现本任务提供该输入路径。Swarm 实查未启用；共享宿主的其他构建工作负载不在此判断范围 |
| 两项 Swarm/SwarmKit 问题 | Swarm overlay 防火墙变化，或 worker 证书与 manager 选举场景 | 本配置不启用 Swarm/overlay；宿主 Swarm LocalNodeState 实查为 inactive |
| go-jose RSA JWK 解析拒绝服务 | 解析攻击者构造的 RSA JWK | 不宣称补丁已回补或全局不可达；当前不向用户暴露 daemon/密钥输入，只拉取三份官方固定摘要镜像。本次明确授权仅接受该受限运行范围，后续生产仍需补丁/供应链复核 |
| zstd 解压 panic | 解压攻击者构造的 zstd 数据 | 与拉取/导入等解析路径有关；digest 锁定不等于修复解析器。前轮对同一固定摘要的查询确认三镜像层为 gzip，记录保存在本分支 7a69afc 的 images.json；未发现这些层直接提供 zstd 输入，但不能扩大为整个宿主无此风险 |

上游原始说明：[BuildKit Git resolver](https://github.com/moby/buildkit/security/advisories/GHSA-2fqp-xg6f-v7gj)、[BuildKit 控制 API](https://github.com/moby/buildkit/security/advisories/GHSA-w26x-xg27-7qjc)、[go-jose JWK](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q)、[zstd](https://github.com/klauspost/compress/security/advisories/GHSA-fpmh-frq8-7rj8)。

## 实测问题与接续边界

首轮三个容器均 healthy，但 Caddy 只接 `internal` 网络，实际 `NetworkSettings.Ports["8443/tcp"]` 为空，宿主 HTTPS 失败。新增代理独占 `ingress` bridge 后，真实绑定为 `127.0.0.1:8443`；Gitea/PG 继续仅使用内部网络，不暴露数据库和 Git 端口。该问题是部署网络配置问题，已在同一个 29.9.2 Engine 上修复，不需要升级解决。依据：[Compose internal 网络](https://docs.docker.com/reference/compose-file/networks/)、[bridge 端口发布](https://docs.docker.com/engine/network/drivers/bridge/)。

当前服务保留运行，入口 `https://localhost:8443/`。真实状态见 environment.json、deployment.json、runtime.json 和 lifecycle-commands.json；53 项本地单元/协议替身另记 checks.json。SSH 正向、用户仓库读写、跨机角色接入、独立执行区及完整安全验收仍未完成，不由这次部署自动解锁。
