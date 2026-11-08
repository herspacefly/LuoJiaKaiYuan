# T-B02 证据与复跑

本分支的三服务受控维护平台已在 Engine29.9.2 / Compose5.6.1 真实部署并完成本地运行验证；T-B02 全部验收仍未 Done。开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`；被检查源码 SHA 和远端 PR 以 [交接](../../../planning/ai-handoffs/T-B02/handoff.json)为准。

| 记录 | 实际范围 |
| --- | --- |
| [images.json](images.json) | 三个官方候选 tag/index/linux-amd64 摘要匹配；不是签名/SBOM或无漏洞证明 |
| [environment.json](environment.json) | 当前真实 Client/Server29.9.2、API1.56、Compose5.6.1、运行资源与安全能力、Swarm inactive |
| [checks.json](checks.json) | 现有 Compose5.6.1 静态、53 项单元/协议替身、shell 与差异检查及输入 SHA256 |
| [compose-offline.json](compose-offline.json) | 独立 Compose 官方资产 SHA256、配置检查命令和范围；不连接 Engine |
| [proxy.json](proxy.json) | 原生 Caddy 真实配置/回环监听/TLS、13 条路径及不受信 CA 反例；上游为合成服务 |
| [docker-version-assessment.md](docker-version-assessment.md) | 用户追问后的功能/候选安全门槛区分及上游补丁适用性；无 29.9.3 功能最低版本证据 |
| [deployment.json](deployment.json) | 实际三服务版本、健康/权限/资源、回环绑定、网络归属和数据盘观察，服务保留运行 |
| [runtime.json](runtime.json) | 真实 Gitea/PG/HTTPS、实际容器参数、数据库正反例及 down/up 临时数据保留 PASS；SSH 正向 NOT_RUN |
| [lifecycle-commands.json](lifecycle-commands.json) | 本次真实 stop/up、停止时 HTTPS 必须失败、恢复后验证通过；下线重建保留另见 runtime.json |
| [fixed-findings.json](fixed-findings.json) / [review.md](review.md) | 已复现缺陷与修复、AI 技术复核，非人的独立领域批准 |
| [coordination.patch](coordination.patch) | 根入口/公共提示词及 infra 父入口旧状态修复提议，未应用 |

从仓库根复跑本地部分（新副本先按[平台手册](../../../../infra/platform/README.md)初始化；不会启动 Compose 平台）：

```bash
python3 docs/acceptance/evidence/T-B02/collect_checks.py
python3 infra/platform/check_images.py --report docs/acceptance/evidence/T-B02/images.json
python3 infra/platform/check_proxy.py --install-tool --report docs/acceptance/evidence/T-B02/proxy.json
git apply --check --unidiff-zero docs/acceptance/evidence/T-B02/coordination.patch
```

`check_proxy.py --install-tool` 只安装已锁的官方 Caddy 工具，在临时回环端口使用可信合成上游，结束关闭自身进程；不执行上传内容。发布包校验为 SHA512，二进制本地锁为 SHA256，工具签名未验。生产 TLS/真实 Gitea 的链路结果不沿用此报告。

早期无 Engine 时的独立 Compose5.7.0 和原生 Caddy 记录仅作为各自静态/协议替身证据保留；当前部署使用系统 Compose5.6.1。本轮 `check_images.py` 已通过现有 Ubuntu Docker CLI 对三个官方 registry 重查摘要。签名/SBOM 与完整依赖许可审核仍 pending，manifest 匹配和启动成功不替代供应链结论。

用户明确授权在29.9.2继续后，按[版本适用性复核](docker-version-assessment.md)修订候选门槛并保留能力/权限/关闭入口检查。真实运行发现并修复代理全 internal 网络导致宿主端口未发布的问题；当前只有代理接入 ingress，edge/data 保持内部，见部署清单。所有临时数据由运行探针自行清理，未清卷；现有服务保持 healthy。

真实复跑入口（会短暂中断本实例，已有使用者时先协调）：

```bash
python3 infra/platform/manage.py verify
python3 infra/platform/verify_runtime.py --report docs/acceptance/evidence/T-B02/runtime.json
```

本次真实运行不包含 SSH 正向、用户仓库、跨机实例、CI/扫描/隔离、空白恢复或非作者领域批准。后续按原任务边界逐项验收，不把维护平台 PASS 当整条安全链通过。

B 维护的 infra 父入口已同步真实部署状态；A 维护的根 README/公共提示词只提供补丁，未越界应用。`coordination.patch` 可由维护者在接受该实现时应用，须随新基线复查，不能把该提议当作已授权修改。
