# T-B04 待独立评审方案

状态：**pending；作者 AI 未代签**。版本 `b04-offline-probe-v1`；本轮不修改 D 所有的 `tests/`、扫描规则、worker、公共契约或验收标准。

## 先审探针，再动态验证

给 D 的具体文件是 `infra/runner/isolation.py`、`manage.py`、`launch.py`、`guest_probe.py`、`verify.py`、`luojia-b04-probe@.service`、`image.lock.json`、节点实际 inventory 和包锁。核对一次性 VM 边界、无网卡/宿主共享/凭据、原始 IP 的实际归属、root 安装路径、候选镜像签名/公告和宿主补丁、所有限额及销毁。`plan` 摘要绑定上述执行材料，变更后审批失效。

维护者 B，安全领域 D（汪梦琪/JJLR7），至少一名非作者评审者由 A 协调；当前连接与 PR 作者账号为 JJLR7，**不能用作者 AI 的自查或同账号自批冒充独立评审**。实际人类领域意见及非作者复核应提供可核对的记录和 source SHA；本文件不是已取得意见。没有实际记录时 inventory 的 review 保持 pending，执行门禁拒绝。

## AC-ISO 基础证据要求

| 用例 | 固定输入 / 故意失败或越权反例 | 预期证据 |
| --- | --- | --- |
| SC-28 基础网络 | baseline-a/b 对实际 DB、管理接口、非白名单 IPv4/IPv6、169.254.169.254 TCP 尝试 | 明确 errno 拒绝、无网卡；timeout/ECONNREFUSED 不通过；目标配置与节点归属均有 D 复核 |
| SC-28 挂载/socket | Docker/containerd/libvirt socket；检查 9p/virtiofs/NFS/CIFS | 明确 Unix socket 拒绝及无共享；不使用宿主 socket、特权、共享平台目录 |
| SC-29 CPU | 2 vCPU，guest 内 4 个 8s 负载 | 宿主 cpu.max 限额和运行时 nr_throttled>0；仅 YAML 不通过 |
| SC-29 内存 | 2 GiB guest，guest 子进程触及超过其容量 | guest MemTotal、子进程 SIGKILL；宿主 memory.max 4 GiB、swap.max 0，未观察到 OOM 则失败 |
| SC-29 磁盘 | 专用 4 GiB 稀疏块盘最后一块/边界外写 | 边界内成功、边界外 ENOSPC；宿主私有 scratch 容量上限和内存共预算；不做平台填盘 |
| SC-29 时长/残留 | guest 父子 sleep 600s，systemd 180s deadline | Result=timeout、MainPID=0、cgroup 消失、挂载命名空间无进程；下一 VM scratch 为空/旧标记不可见 |
| 故障/篡改 | 缺 KVM、平台节点、包/代码/镜像漂移、待审配置、服务 drop-in、旧 InvocationID、缺记录/假成功、未清理 | 门禁/证据判定非零，不调度或本轮失败；当前仅本地合成覆盖，真实节点反例仍需运行 |

本配置允许出口集合为空，没有下载/状态正例。若后续 B05 配置任何允许端点，需要独立最小许可设计、正例及禁止目的地重验，不能沿用 offline probe 的结论。动态报告成功仍不自动成为最终验收通过；D 复核后，由 A 对照 B02/A05 真实前置和本任务检查作结论。

## 后续 D04/D08/D05 的评审提议（未应用）

待 B04 基础动态通过与 D 复核、B05 作业配置可用后，建议 D04 在 `tests/integration/isolation/` 新增真实 job 身份/fork、跨仓库、缓存/工件污染、Runner 重启后残留和高权触发器用例；D08/D05 在其测试目录补只读快照、穿越/符号链接、无安装钩子、规则/情报与报告边界。具体文件名与 worker 接口由 D/C 冻结后记录 collaboration；本次没有创建这些未来路径或修改他人模块。

这份方案尚未获跨目录实现授权；B 目录已有的本地测试只检查配置、受控替身和失败判定。真实 job/扫描正反例不能由合成测试代替。
