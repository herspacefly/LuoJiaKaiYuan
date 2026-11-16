# 共机专用运行时网络维护

仅适用于本轮固定受审无害样例演示。当前 Engine 29.9.3/70efc0e 的 `bridge=none` 启动路径会按全局名称删除宿主 `docker0`；不同 socket/containerd namespace 不能隔离该操作。另一个删除条件是已有默认桥、非空 `default-address-pools`、`live-restore=false`。精确源码与实测记录见 [D04 发现](../../docs/acceptance/evidence/T-D04/runtime-network-finding.md)，不能把三个现有平台容器 healthy 当作默认网络可用。

配置使用预建独占桥 `lj-b04-ci`、地址 `198.18.255.253/30`，对应网段 `198.18.255.252/30`，显式 `default-address-pools: []`。该地址仅在现场核对宿主所有地址、全部路由表、IPv4/IPv6策略规则及两 daemon 的 IPAM 后使用；换环境必须重新审查冲突。桥不挂物理口或平台 veth，不接受 job 端点。所有 job 仍 `network=none`，没有 socket、平台卷或凭据；不要以桥存在放松 job 断网策略。

`iptables/ip6tables/ip-forward/ip-masq` 保持 false。它们表示专用 daemon 不管理这些能力，不代表宿主既有转发规则被隔离；动态网络拒绝仍是必需结果。禁止设置 `bip`、非空地址池、CLI bridge/地址池覆盖，禁止回退到 `bridge=none` 后重启。

## 归属、启动和退出

`runtime_network.py ensure|check|rollback` 只处理 `lj-b04-ci`。回执为 `/var/lib/luojia-b04-network/bridge.json`，目录0700、文件0600，包含源码/策略摘要、随机 `ifalias`、ifindex、地址、变更前后快照；带私有排他锁。陌生同名接口、地址/路由漂移、端口、来源摘要不匹配均拒绝，不接管或广泛清理。

`luojia-b04-docker.service` 的 `ExecStartPre` 调用 ensure。普通重启验证原有桥；宿主重新启动导致接口丢失时，只有前置检查通过才创建新 generation 并保留历史回执。不能用本地替身测试宣称服务器整机重启已验证，本轮只受控重启专用组件。

首次创建或 rollback 要求专用 daemon 已停止、MainPID=0、私有 socket 无监听；start-pre 可以在主进程尚未启动时创建。安装器只允许精确已知旧 Docker unit 增加该 prestart 行，保存原 unit；未知单元差异拒绝。已经有作业时不能进行维护；与控制器使用同一个 `/run/luojia-b04/controller.lock` 互斥，先核任务为空再操作。不要持有这个锁等待依赖它的自动 recover 完成。

```bash
/home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/runtime_network.py check
```

计划回滚前先保留当前回执与网络快照，停止**专用** daemon，确认零端点、零 ports 和精确归属，再执行：

```bash
/home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/runtime_network.py rollback
```

该命令仅撤销项目桥，不恢复旧的危险 daemon 配置，不启动任何 daemon，不处理 `docker0`。正常运行中不自动删除已恢复的平台桥。配置、源码、回执或接口漂移时保留现场，不为通过验收而重建共享平台网络。

## D04 既有缺桥恢复与复验

2026-11-16当前配置已部署，平台缺桥已恢复，默认桥正控、B04基础/专用组件重启和完整D04固定作业回归已通过；精确来源和实际报告见[D04证据](../../docs/acceptance/evidence/T-D04/README.md)。下列一次性恢复步骤是维护参考，不是正常开发的重复启动步骤。

一次性工具 [platform_bridge_recovery.py](../../tests/integration/ci_isolation/platform_bridge_recovery.py) 只接受该服务器精确 platform daemon ID、builtin network ID、单一明确 IPv4 IPAM、MTU1500、IPv6关闭及零端点。它先要求新私有配置已经实际启动、独占桥归属和 daemon 运行参数匹配，再 plan/apply；未知同名接口或地址/路由冲突停止。plan/apply/rollback 共用控制器维护锁，源码摘要漂移拒绝。

操作仅新增缺失的 `docker0`、其元数据规定的 `172.17.0.1/16` 地址和对应内核路由；不重启平台 daemon、不修改已有 Compose 网络、iptables、默认路由或数据库。固定本地管理 MAC 防止接入正控 veth 时桥 MAC 自动漂移；关闭该接口 IPv6自动地址生成，仅允许已知内核 local multicast route。变更前后快照和精确回滚保存在 root 私有 receipt。已有 endpoint/port 或未知地址/路由时拒绝删除；部分创建失败也须保留可审计归属。

命令只在指定演示服务器、当前源码已核对时使用；需要再次维护时，先从同一受审提交将一次性工具导出到下例路径，不覆盖历史工具或恢复回执。receipt 必须是新的 root 私有路径，不能覆盖其他任务文件：

```bash
/home/herspacefly/luojia-venv/bin/python /opt/luojia/d04-review-20261115/tests/integration/ci_isolation/platform_bridge_recovery.py plan --receipt <新的私有receipt>
/home/herspacefly/luojia-venv/bin/python /opt/luojia/d04-review-20261115/tests/integration/ci_isolation/platform_bridge_recovery.py apply --receipt <同一receipt>
```

失败保留现场。只有本次创建对象仍精确归属、无端点/ports、无未知地址或路由时，才可使用同版本工具 `rollback --receipt <同一receipt>`。rollback 也保留 before/after 和失败状态，不自动删除已经正常使用的平台桥。

恢复后必须实际运行默认 bridge 正控、B04固定基础 suite、专用组件重启/自动回收及 D04 完整 suite，记录原平台容器 ID/健康、接口/地址/路由/规则/网络保持、job 无网络与限额、取消/超时和残留。来源、FAIL、NOT_RUN、人的独立决定分别记录于 [D04证据](../../docs/acceptance/evidence/T-D04/README.md)，本说明中的方案不代表测试已经通过。
