# D04-R04：共机运行时误删平台 docker0

2026-11-15发现故障，2026-11-16继续原PR #26修复并复验。现役配置和操作入口见 [运行时网络维护](../../../../infra/runner/runtime-network.md)，本轮报告见 [D04证据](README.md)。原始环境留在 [history/environment-before-original.json](history/environment-before-original.json)，不把平台三个容器healthy当作默认桥可用证明。

## 原因与证据界限

B04受控重启后，平台Docker仍保留默认`bridge`网络元数据，但宿主`docker0`消失；随后默认bridge的临时Gitea启动失败125。平台Gitea/PostgreSQL/Caddy使用各自Compose网络，所以仍healthy。A06/C04也保留过相同缺桥错误，D04不是首次观察到该现象；本轮明确定位了专用daemon启动/重启的删除机制。

现场两个daemon均为Engine29.9.3 / GitCommit70efc0e，数据根/socket/containerd地址及namespace不同，却没有独立宿主网络namespace。该精确版本`configureNetworking`在禁用桥接时调用`removeDefaultBridgeInterface`；后者按全局名称`docker0`查找并删除，不校验data-root归属。另一个删除条件是已有默认桥、非空`default-address-pools`且`live-restore=false`。机制与现场相符；本轮没有追踪每次netlink syscall，不把源码分析说成另一轮删除复现实验。[网络初始化源码](https://github.com/moby/moby/blob/70efc0e/daemon/daemon_unix.go#L783-L837) · [删除函数](https://github.com/moby/moby/blob/70efc0e/daemon/daemon_unix.go#L1165-L1172)

`iptables=false`控制防火墙规则管理，不能阻止这个接口删除操作。Docker官方将单宿主多daemon标为experimental，分开socket和数据目录不能保证宿主网络互不影响。[官方多daemon说明](https://docs.docker.com/reference/cli/dockerd/#run-multiple-daemons)

## 实际修复

专用daemon改用预建、带归属回执的`lj-b04-ci`，显式空地址池；地址`198.18.255.253/30`只在核对两daemon的IPAM、宿主地址/路由/策略规则后使用。启动前验证所有权、地址、无端点和漂移；遇未知对象拒绝。iptables/ip6tables/ip-forward/ip-masq继续关闭，所有job仍`network=none`，不使用该桥。

平台`docker0`按精确daemon/network ID、builtin元数据、零端点和无网段冲突前置恢复原`172.17.0.1/16`，固定本地MAC并关闭接口IPv6自动地址生成；没有重启平台daemon、改原Compose网络、默认路由、防火墙或数据库。一次性恢复工具只对精确本机维护对象有效，正常开发不应重复执行恢复或回滚。

首轮宿主忽略alias-on-create，以及第二轮安装目录权限前置不匹配的失败均保留原始root私有记录。本轮导出[历史维护收据摘要](runtime-repair-history.json)，明确它不是再次安装。实际内核还会保留已知IPv6本地multicast路由；正控容器退出后可带`linkdown`。修正取证器的显式IPv4/IPv6分族和完整快照稳定等待，保留真实字段，不靠忽略未知路由通过。

## 本轮复验要求

默认桥受控TCP必须可用；专用组件重启/自动回收后，平台接口、地址、IPv4/IPv6全路由表、规则、网络对象、防火墙与原容器身份健康保持；固定job继续断网、无挂载/凭据，并满足限额、取消/超时、身份撤销和零残留。完整结果与精确源码摘要由README关联，不用临时自建fixture网络绕过缺桥。

本轮只受控重启专用组件；宿主整机重启、任意不可信代码、恶意/逃逸实验和生产安全均不在通过声明中。未来升级或重配daemon后须重跑本轮相关回归，禁止回退到`bridge=none`后重启。
