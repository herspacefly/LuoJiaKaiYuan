# B02 Docker 版本要求复核

2026-11-08，Asia/Shanghai。范围为当前 PR #15 的受控 Gitea/PG/Caddy 平台，不涉及 Runner、用户构建、扫描或生产部署。

**结论：没有找到 B02 功能必须依赖 Engine 29.9.3 的证据。现有版本拒绝来自 `manage.py require_engine()` 的候选安全版本硬比较，不是启动后发现的兼容错误。** B01/A03 将 29.9.3 列为含安全修复的实验候选，并未证明它是最低可运行版本；本次不应把“候选版本”直接转述为“必须升级才能做本任务”。

当前仍无法连接 Engine，故尚不能宣布 29.9.2 或其他版本真实启动通过。本轮保留原候选安全拦截，只修正其提示和文档；没有根据“功能可能兼容”直接豁免安全风险，也没有升级或重启共享 Desktop。恢复现有 Engine 后，应读取真实版本、实际配置和相关风险，再在本 PR 修订版本支持范围；不要求操作者先升级才能做兼容性判断。

## 功能与门槛来源

| 对象 | 本次查到的事实 | 可以得出的结论 |
| --- | --- | --- |
| Compose | 仅 image/digest、内部 bridge 网络、命名卷、文件秘密、健康检查、只读根、capabilities/security_opt 和资源限额；无 build、Swarm/overlay、Runner 或宿主 socket | 没有发现依赖 29.9.3 新功能的配置项 |
| 启动入口 | `require_engine()` 在 Compose 启动前直接比较版本；原 PR 因 29.9.2 小于 29.9.3 被拒绝 | 该失败不是 Gitea/PG/Caddy 的实际兼容失败 |
| 候选文件 | `docs/architecture/system.md` 与 ADR-0001 明确写候选、尚未冻结；选择理由是包含安全补丁 | 候选版本仍值得推荐，但不足以证明功能最低版本 |
| 独立静态验证 | 官方摘要锁定的 Compose 5.7.0 对实际配置和秘密权限/关闭入口检查通过，未连接 Engine | 静态配置可独立验证；不证明任何 Engine 的运行兼容性 |
| Docker API | 官方说明客户端和服务端会协商共同 API，只有使用新增功能时才需要对应能力；本机真实 Server/API 未读到 | 应核对能力与实际运行结果，不能仅靠候选补丁号作兼容结论 |

API 依据：[Docker Engine API 与版本协商](https://docs.docker.com/reference/api/engine/)。端口安全有实际的版本关联：Docker 官方说明 28.0.0 之前的 localhost 发布端口可能被同二层网络主机访问，见[端口发布文档](https://docs.docker.com/engine/network/port-publishing/)。因此本次结论也不表示可以任意退回旧版本。

## 29.9.3 补丁的适用范围

按 [Docker 官方 29.9.3 发布说明](https://docs.docker.com/engine/release-notes/29/#2993)逐项核对。下表为源码/配置与公告的适用性分析，未执行漏洞利用，也不替代实际 Engine、镜像依赖和安全领域验收。

| 修复 | 上游前提 | 对本任务的判断 |
| --- | --- | --- |
| 两项 BuildKit 问题 | 特定 Git 构建定义，或不可信客户端可调用 BuildKit 控制 API | 当前 Compose 无 build，不接用户构建/CI、不向服务挂 socket；未发现本任务提供该输入路径。共享宿主的其他工作负载不在此判断范围 |
| 两项 Swarm/SwarmKit 问题 | Swarm overlay 防火墙变化，或 worker 证书与 manager 选举场景 | 本配置不启用 Swarm/overlay；宿主是否还承担其他 Swarm 工作负载尚未核实 |
| go-jose RSA JWK 解析拒绝服务 | 解析攻击者构造的 RSA JWK | 不能从“不运行构建”自动排除；还需核对 Engine 实际二进制依赖和可达认证/密钥输入 |
| zstd 解压 panic | 解压攻击者构造的 zstd 数据 | 与拉取/导入等解析路径有关；digest 锁定不等于修复解析器。本次三个锁定镜像的层均为 gzip，见 images.json；未发现这些层直接提供 zstd 输入，但不能扩大为整个宿主无此风险 |

上游原始说明：[BuildKit Git resolver](https://github.com/moby/buildkit/security/advisories/GHSA-2fqp-xg6f-v7gj)、[BuildKit 控制 API](https://github.com/moby/buildkit/security/advisories/GHSA-w26x-xg27-7qjc)、[go-jose JWK](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q)、[zstd](https://github.com/klauspost/compress/security/advisories/GHSA-fpmh-frq8-7rj8)。

## 接续操作

1. 启动现有 Desktop，启用当前 Ubuntu 的 WSL integration；读取 `docker version` 的 Client/Server 和 `docker info`，确认目标为本机 Linux/amd64，核对运行时资源限制和实际 Swarm 状态。无需先更换 Engine 才进行这些只读检查。
2. 对真实版本核对上述公告的依赖/输入路径及当前镜像层；有已修复回补版本也按真实组件证据判断，不只比较版本字符串。现有候选门禁的修订和相关回归在本任务 PR 中审查，不另改共享 ADR 或安全基线。
3. 运行条件及适用性明确后，再做受控三服务 up、HTTPS/关闭入口、DB 正反例和 down/up 持久化；未运行项目保持 NOT_RUN，不把静态通过或版本说明当部署成功。
