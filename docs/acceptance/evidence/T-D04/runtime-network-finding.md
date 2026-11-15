# D04-R04：私有运行时重启会删除共机平台的 docker0

2026-11-15（Asia/Shanghai）。状态：**真实故障待 B 修复；方案尚未实施，修复后动态检查 NOT_RUN**。本项属于本轮单机共机生命周期边界，不能因固定 job 仍断网或已有平台容器 healthy 而放行。本文没有修改 B 源码、平台网络、iptables、服务或真实数据，也没有生成待直接执行的运行时补丁。

## 本轮事实与证据界限

D04 主任务在执行 B04 `restart_probe.py` 后观察：平台 daemon 仍保留默认 `bridge` 的网络元数据，但宿主 `docker0` 接口消失；随后依赖默认 bridge 的临时 Gitea `docker run` 返回125、提示设备不存在。原平台 Gitea/PostgreSQL/Caddy 三个容器仍 healthy，使用各自 Compose 网络，故其健康不能证明默认桥未受损。私有 daemon 设置 `bridge=none`，其网络清单没有 bridge。

上述网络故障由主任务现场观察提供，本子任务未连接服务器、未再次重启或复现删除；网络接口/默认桥 inspect/错误输出的原始材料须由主任务关联归档，本文不把机制分析当作另一轮现场实验。[environment-before.json](environment-before.json) 记录两个 daemon 的实际 `ServerVersion=29.9.3`、不同 ID/data-root/containerd 地址和 namespace；版本不是29.9.1。

主任务追加只读查询提供如下精确构建信息；对应原始版本输出待主任务归档：两个 daemon 均 Engine `29.9.3`、`GitCommit=70efc0e`、`BuildTime=2026-11-03T21:41:44Z`、Module `github.com/moby/moby/v2`、ModuleVersion `v2.0.0+unknown`；containerd `2.4.2` / `b7a25261e029d68978bbf290df0a62fc819b3c51`；runc `1.5.2` / `v1.5.2-0-g29dd3dc2`；kernel `5.10.134-19.8.al8.x86_64`。官方发布标记为 `docker-v29.9.3`，发布页指向 `70efc0e`，与现场短构建号相符；错误路径 `v29.9.3` 的404不代表该版本不存在。[Docker/Moby 29.9.3 官方发布](https://github.com/moby/moby/releases/tag/docker-v29.9.3)

## 精确版本源码解释

已查询 `docker-v29.9.3` 及 `70efc0e` 的正式源码。`configureNetworking` 在没有活动 sandbox 时初始化网络；当 `DisableBridge` 为真，直接调用 `removeDefaultBridgeInterface`。该函数按全局名称 `docker0` 查找 netlink 接口并删除，没有检查它属于哪个 daemon 的 data-root。不同 socket/containerd namespace 不能隔离这个宿主网络命名空间操作。当前私有配置和 systemd 单元未提供独立网络命名空间，因此源码机制与现场故障相符；删除的精确调用现场未单独审计，不伪造 syscall 追踪。[29.9.3 网络初始化及删除实现](https://github.com/moby/moby/blob/docker-v29.9.3/daemon/daemon_unix.go#L783-L837) · [70efc0e 删除函数](https://github.com/moby/moby/blob/70efc0e/daemon/daemon_unix.go#L1165-L1172)

此版本还有第二条删除路径：已有默认桥网络、`default-address-pools` 非空且 `live-restore=false` 时也会删除 `docker0`；该条件没有当前 master 后来增加的自定义 bridge 名称保护。因此不能用 master 的注释或条件替代现场版本，也不能只把 `bridge` 改成另一名字便宣称解决。[29.9.3 对应条件](https://github.com/moby/moby/blob/docker-v29.9.3/daemon/daemon_unix.go#L819-L835)

Docker 官方将单宿主多 daemon 标为 experimental，要求分离桥、数据根、执行根、PID/socket 等；文档亦给出 `bridge=none` 的无网络示例。但该示例不能覆盖本次精确版本在共享宿主网络命名空间中的删除副作用。`iptables=false` 只控制防火墙规则管理，不能阻止上述 netlink 接口删除。[Docker 多 daemon 正式说明](https://docs.docker.com/reference/cli/dockerd/#run-multiple-daemons)

## 提交 B 决策的最小候选

建议先评估**私有运行时独占的预建命名桥**，不修改上游核心。此为基于正式接口和上述源码的工程方案，尚未证明可用：

1. 由 B 选择只属于 B04 的桥名，例如 `lj-b04-ci`，核对无同名外来接口、平台/VPC/宿主路由和现有网段，明确一个不重叠的项目保留 IPv4/CIDR；不在本文拍定地址。桥不接物理口、平台 veth 或现有平台桥。
2. 私有 daemon 的 `bridge` 使用该预建桥，明确拒绝非空 `default-address-pools`（包含 CLI/实际生效值），不使用 `bip` 为用户管理桥指定地址。此版本要求非默认名称的默认桥预先创建；其 IPAM 会读取已有桥地址，因此不能省略地址/路由影响核对。[29.9.3 bridge 名称与 IPAM](https://github.com/moby/moby/blob/docker-v29.9.3/daemon/daemon_unix.go#L918-L1039) · [非默认桥创建要求](https://github.com/moby/moby/blob/docker-v29.9.3/daemon/libnetwork/drivers/bridge/setup_device_linux.go#L14-L18)
3. 继续保持 `iptables=false`、`ip6tables=false`、`ip-forward=false`、`ip-masq=false`；所有 job 仍必须显式 `network=none`，容器配置复核和四类网络拒绝检查保留。运行时存在一个未给 job 使用的默认桥，不能被写成 job 已获网络权限；也不能再宣称 daemon 完全不创建/管理宿主桥接口。
4. 安装器只创建/检查项目独占接口与地址，保留所有权凭证；遇到已存在的未知对象或配置漂移拒绝，不接管、删除、重命名或修复平台 `docker0`。由 B 在受控环境先验证启动/重启路径不删除外来接口，再申请实际环境所需变更范围。

候选涉及宿主新增接口/路由，须由 B/A 确认范围并由 B/D 复核；当前授权没有允许 D 直接改 B 配置或修复平台网络。它改变配置校验和运维职责，故本次不提供声称可直接安全应用的一行 JSON 补丁。

如候选在精确构建上仍不能保证宿主网络独立，备选为同机专用运行时的**统一私有网络命名空间**：dockerd、containerd、shim及相应回收路径需设计一致的 namespace 生命周期，继续经私有 Unix socket 受控访问。只对 dockerd 加 `PrivateNetwork=yes` 而不核对其余进程/网络引用不足以成为方案。该路线范围更大，尚未设计、实现或实测，不作为本次绕行操作，也不要求额外服务器。

## 需要 B 维护的文件与验收

| 文件/接口 | 必需配套修改或核对 |
| --- | --- |
| `infra/runner/runtime/daemon.json` | 私有桥选择、禁止非空地址池、保留防火墙/转发关闭；平台 daemon 配置不在此提案范围 |
| `infra/runner/setup_runtime.py` 与相应 `runtime/` 单元 | 替换硬编码 `bridge=none` 的校验；独占接口/地址准备、归属与漂移拒绝、启动前后验证及精确回收；若选 namespace 方案则另审服务依赖 |
| `infra/runner/tests/test_runtime.py` | 配置拒绝反例、外来桥/地址/规则不得接管；本地替身检查不能代替宿主动态效果 |
| `infra/runner/restart_probe.py` 与 D04 回归 | 增加重启前后宿主 bridge/路由/防火墙和平台网络对象比较，包含无关接口及默认 bridge 保持；不能只检查三个容器健康和 CI 容器回收 |
| `infra/runner/README.md` 与 B04/B05 交接/摘要 | 更新“无桥接修改”陈述和操作/恢复边界，绑定实际变更后的源码、配置和实测证据 |

修复的动态通过条件为：经授权只重启本项目专用运行时后，平台 `docker0`（若复验前存在）、全部平台网络接口/路由/防火墙及原容器身份健康保持，且受控平台默认桥正向检查仍可用；专用 daemon/containerd/限额/准入/回收保持，job 实测仍断网、无挂载和凭据。若复验前 `docker0` 已缺失，必须由 B 另行制定并获授权的平台网络恢复计划；不得由 D 擅自重建、重启平台 daemon 或将“仍然缺失”当作无变更通过。恢复方案需核对平台原 CIDR/gateway/端点/规则，失败时保留现状、暂停新演示作业并交 B，不能以回退到有删桥风险的旧配置后再次重启作为自动恢复。

D04 为继续独立回归，计划仅让任务临时 Gitea fixture 使用精确归属的任务专用用户桥；这是测试绕行，**没有修复私有运行时删平台桥的问题**，不能计为本项通过。该桥的创建/销毁及部分启动失败残留另由主任务记录，不能跨用本节尚未确定的运行时方案。

本子任务实际检查仅为读取本项目配置、环境文件与官方精确版本源码/文档，以及文档差异检查；未运行服务、未产生网络补丁、未执行故障注入。B 决策、实现、真实前后对比与独立评审均未完成。
