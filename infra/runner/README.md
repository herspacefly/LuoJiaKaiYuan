# T-B04 一次性执行 VM 与基础隔离探针

版本 `b04-offline-probe-v1`。当前交付可部署配置、执行门禁、固定探针和本地合成检查；**独立执行节点尚未提供，动态验证 NOT_RUN，不能启动 CI/扫描，也不能标记 AC-ISO 通过**。状态与实际证据分别见 [handoff](../../docs/planning/ai-handoffs/T-B04/handoff.json) 和 [证据索引](../../docs/acceptance/evidence/T-B04/README.md)。

## 实现与取舍

候选采用独立执行节点上的 Linux KVM/QEMU，systemd 管理一次性 VM。复用成熟虚拟化与 cgroup；没有自研虚拟机、账号系统或 Git 服务。与平台节点分离仍须由资源归属记录和 D 复核证明。machine-id 的不同只作防误操作检查，不能单独证明物理/虚拟化边界。

本阶段固定为 **offline probe only**：没有网卡，不注册 Runner，不传入仓库、用户脚本、模型密钥、平台账号、SSH key、注册 Token 或 job Token。基础探针没有必要下载/状态端点，允许出口集合为空；这是基础拒绝测试，**不是 Gitea 下载/状态正例或完整 CI 验收**。B05/D04 后续需要通信时必须另审受限传输方案，重新验证网络/身份；不能直接给本配置加网卡、代理或 socket 后沿用本次结论。

| 边界 | 具体实现 / 当前限制 |
| --- | --- |
| 硬件边界 | `q35,accel=kvm`，不允许 TCG 回退；无网卡、共享文件系统、vsock、宿主目录、Docker/管理 socket；不安装 guest agent |
| VM 资源 | 2 vCPU、2048 MiB RAM、只读基镜像的临时快照、4 GiB 稀疏临时块盘；基镜像虚拟大小要求 ≤16 GiB |
| 宿主资源 | 每服务 CPUQuota 200%、MemoryMax 4 GiB、swap 0、TasksMax 64、运行总时限 180s（含启动/检查）、停止宽限 5s；并发 1，由验证器文件锁控制 |
| 临时存储 | 私有 `/scratch` tmpfs 上限 4 GiB；`/tmp`、`/var/tmp` 各 16 MiB，`/run` 为空只读 tmpfs。临时磁盘和根快照共同使用 scratch；tmpfs 也计入宿主内存上限，**不承诺 4 GiB 可用数据容量** |
| 凭据/权限 | QEMU 以 DynamicUser + kvm 附加组运行；空 capability、NoNewPrivileges、设备访问仅 KVM/基础伪设备、宿主文件系统只读、home 隐藏、VMM 独立网络和 AF_UNIX 限制；运维 root 仅安装/验证，不进入 VM |
| 生命周期 | 无 Restart、KillMode=control-group、超时强杀全部进程；挂载命名空间随全部进程退出回收 tmpfs；验证器检查 cgroup、MainPID 和命名空间消失，下一 VM 检查标记不存在及 scratch 为空 |

相比在独立节点上直接跑容器，此方案增加 KVM、systemd、cloud-init 和基镜像维护成本，也需要可用嵌套虚拟化或专用主机；收益是每次独立内核与可销毁磁盘。libvirt/云厂商一次性 VM 是后续替代候选，未擅自采购或替换平台架构。`image.lock.json` 锁的是受审探针的 Ubuntu 基镜像候选，不冻结平台核心版本；宿主实际包版本和完整传递安装清单必须在目标节点另锁、审安全公告。镜像哈希只来自上游 HTTPS 校验表，本轮未下载镜像/验签。

## 本机可运行的检查

只需 Python 3.12 标准库与系统已有 systemd-analyze；没有 PyPI 运行依赖，不需安装 QEMU、Docker 或执行任何仓库样例。

```bash
python3 infra/runner/manage.py plan --inventory infra/runner/node.example.json
python3 -m unittest discover -s infra/runner -p 'test_*.py' -v
systemd-analyze verify infra/runner/luojia-b04-probe@.service
python3 docs/acceptance/evidence/T-B04/collect_checks.py
```

`plan` 只输出配置/待审摘要和 `execution=NOT_RUN`。示例包含文档 IP 和 null，不可执行。直接运行 `python3 infra/runner/launch.py baseline-a` 应退出 2；这是本地门禁拒绝，不能冒充 VM 内网络拒绝。合成测试不连接网络、不运行 `guest_probe.main`、不加载镜像、不执行 CPU/内存压力。

## 独立节点部署步骤（本轮未运行）

这些操作只适用于 A/B 明确归属项目、与平台分离的 **Ubuntu 24.04 amd64 执行节点**。当前聊天环境不满足此条件，不在这里安装或启动。获得节点后由 B 角色 AI 完成配置与命令，成员只需提供资源事实和真实评审，不需要补代码。

1. 提供归属/连接记录、执行节点与平台宿主 machine-id 的 SHA256、实际 DB/管理网/非白名单 IPv4/IPv6 地址、B02 已验证输入 SHA、D 对探针和策略的评审记录及宿主安全/许可复核。不可把云实例同宿主关系或普通容器分网当作独立节点证明。秘密通过独立运维通道注入，不写 inventory。
2. 从获准 Ubuntu 官方软件源安装 `qemu-system-x86 qemu-utils cloud-image-utils genisoimage gpgv ubuntu-cloudimage-keyring`；系统需 systemd≥255、Python≥3.12、可用 `/dev/kvm`、cgroup v2 和 `kvm` 组。节点建议沿 B01 8 vCPU/16 GiB/160 GiB，当前套件一次只跑一个 VM。安装后采集下列锁和事实；变更包或镜像后重新审阅，不能绕过漂移拒绝。

```bash
mkdir -p .local/b04
LC_ALL=C dpkg-query -W -f='${binary:Package}\t${Version}\n' | LC_ALL=C sort > .local/b04/host-packages.lock
sha256sum .local/b04/host-packages.lock
python3 -c 'import hashlib,pathlib; print(hashlib.sha256(pathlib.Path("/etc/machine-id").read_text().strip().encode()).hexdigest())'
cp infra/runner/node.example.json .local/b04/inventory.json
```

3. B 从实际包信息填写 `packages`，将完整锁摘要写入 `host_packages_sha256`；填写节点/实际地址和记录。`review.status` 先保持 pending。`node.example.json` 只作模板，不能把 null、文档地址或人造记录当事实。实际配置留 `.local/`。
4. 根据 `image.lock.json` 的三个固定 URL，把镜像、`SHA256SUMS` 和 `SHA256SUMS.gpg` 分别下载到 `.local/b04/base.img`、`.local/b04/SHA256SUMS`、`.local/b04/SHA256SUMS.gpg`。使用系统包提供的 `/usr/share/keyrings/ubuntu-cloudimage-keyring.gpg` 验签；签名/发布者或摘要不符即停止，不自动换镜像站、关 TLS 或自签。

```bash
gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg .local/b04/SHA256SUMS.gpg .local/b04/SHA256SUMS
sha256sum .local/b04/base.img
python3 infra/runner/manage.py plan --inventory .local/b04/inventory.json
```

5. 把配置、host lock、镜像和签名收据及 `plan.bundle_sha256` 交 D 审核，至少一名非作者复核隔离方案。作者 AI 不填写批准。获真实记录后填写 review 的 reviewer/record/bundle_sha256/status；该摘要覆盖运行代码、unit、镜像锁及除 review 自身外的**全部 inventory**。评审字段是人工决定记录，不是密码学签名；可信运维者应核对记录来源。改代码、包、地址、所有权等均须重审，不能只刷新哈希。
6. 核对目标仍为独立节点后安装固定路径；本代码没有自动远程连接、安装或服务启用行为：

```bash
sudo install -d -m 0755 /opt/luojia-b04 /etc/luojia-b04 /var/lib/luojia-b04
sudo install -m 0644 infra/runner/isolation.py infra/runner/manage.py infra/runner/launch.py infra/runner/guest_probe.py infra/runner/verify.py infra/runner/image.lock.json infra/runner/luojia-b04-probe@.service /opt/luojia-b04/
sudo install -m 0444 .local/b04/inventory.json .local/b04/host-packages.lock /etc/luojia-b04/
sudo install -m 0444 .local/b04/base.img .local/b04/SHA256SUMS .local/b04/SHA256SUMS.gpg /var/lib/luojia-b04/
sudo install -m 0644 infra/runner/luojia-b04-probe@.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/luojia-b04-probe@.service
sudo systemctl daemon-reload
sudo python3 /opt/luojia-b04/manage.py gate
sudo python3 /opt/luojia-b04/manage.py prepare
sudo python3 /opt/luojia-b04/verify.py --report /var/lib/luojia-b04/dynamic-report.json
```

`gate` 会实际核对节点绑定、KVM、全量包锁、代码摘要、root 所有权/非可写父路径、基镜像 SHA、上游签名和无 backing file 的 qcow2。`prepare` 仅在此门禁通过后生成六个只含受审代码的只读 NoCloud ISO；失败删除本次未完成的 seeds，不启动 VM。系统 service 没有 `[Install]`，不启用开机作业。验证器只启动六个固定模式，拒绝未评审 drop-in、旧 journal InvocationID、缺覆盖或假成功。

## 动态用例与故障处理

顺序固定为 baseline-a → cpu → memory → disk → timeout → baseline-b；每个用例都是全新 VM，前一项失败停止。baseline 验证五类实际 IPv4/IPv6 目的地与管理 socket 拒绝、无网卡/共享文件系统、写入且确认无旧标记；cpu 运行 4 个有界负载进程并要求实际 `cpu.stat.nr_throttled>0`；memory 只在 guest 内分配超过其 RAM 的内存并要求子进程被 OOM 杀死；disk 在 4 GiB 临时块盘最后一块写成功、再向边界之外写时要求 ENOSPC；timeout 启动 guest 内父子进程并要求宿主 180s deadline 终止、清理 cgroup/挂载命名空间。没有观察到限制生效视为失败，不能只读 YAML。

网络超时、端口未监听、IPv6 不支持不能判隔离通过。任一 probe record 缺失、重复、绑定不符、guest 失败、资源未限制、残留或条件跳过都非零；成功退出的 QEMU 也不能覆盖 guest 失败。超时用例预期 unit Result=timeout，此用例经明确判据通过后才记 PASS。全过程没有扫描/CI job 或第三方 action。

验证器保留逐用例配置事实、InvocationID、脱敏串口输出、宿主结果与清理判断。成功 unit 用 `RemainAfterExit` 保留已观察的终态，验证器记录后停止该 unit，再核对清理，避免 systemd 回收 inactive 实例后读到空结果；即使验证器中断，180s 总时限仍终止 unit。报告 `PASS` 仍带独立复核 pending，不能据此自动注册 Runner/放行仓库。把报告复核脱敏后存入本任务 evidence，D 按[评审方案](../../docs/acceptance/evidence/T-B04/review-plan.md)复核；完整 job 身份/fork/缓存/凭据恢复另属 B05/D04，扫描路径/只读快照另属 D08/D05。

故障时先保留报告与该 invocation 的 journal；只停止 `luojia-b04-probe@<固定模式>.service`，不终止不明服务。重启后 systemd 不重启 probe，私有 tmpfs 丢失；B 核对项目 unit 均 inactive/failed、MainPID=0、无残留后才重新验证。`prepare` 拒绝覆盖已有 seeds；确认旧套件已结束且证据保存后，B 只移除 `/opt/luojia-b04/seeds/` 再准备新批次。没有默认自动删除基镜像、报告、节点或其他目录。连续三次同因失败须先分析、更换验证方法并记录，不能无限重试。

## 依据与未验证假设

参数依据 [QEMU invocation](https://www.qemu.org/docs/master/system/invocation.html)、[systemd v255 执行配置](https://raw.githubusercontent.com/systemd/systemd/v255/man/systemd.exec.xml)、[资源控制](https://raw.githubusercontent.com/systemd/systemd/v255/man/systemd.resource-control.xml)、[NoCloud 本地磁盘](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html)及 [Ubuntu 固定发布目录](https://cloud-images.ubuntu.com/releases/noble/release-20261017/)。这些是配置依据，HTTP 可访问不证明兼容、安全或部署通过。目标 KVM/驱动、QEMU seccomp、cloud-init 启动时间、OOM/块盘 errno、宿主限制与自动清理均需实际动态输出；当前没有此类输出。
