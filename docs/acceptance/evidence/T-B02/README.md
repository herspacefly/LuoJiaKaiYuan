# T-B02 证据与复跑

本分支交付受控配置和可执行维护/检查入口，T-B02 未 Done。开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`；被检查源码 SHA 和远端 PR 以 [交接](../../../planning/ai-handoffs/T-B02/handoff.json)为准。

| 记录 | 实际范围 |
| --- | --- |
| [images.json](images.json) | 三个官方候选 tag/index/linux-amd64 摘要匹配；不是签名/SBOM或无漏洞证明 |
| [environment.json](environment.json) | 本次 CLI/Compose/Engine、UID 和空容器观察；Engine 29.9.2 低于候选补丁 |
| [checks.json](checks.json) | Compose 静态、40 项单元/协议替身、shell 与差异检查及输入 SHA256 |
| [proxy.json](proxy.json) | 原生 Caddy 真实配置/回环监听/TLS、13 条路径及不受信 CA 反例；上游为合成服务 |
| [runtime.json](runtime.json) | Engine 门槛拒绝，真实部署 BLOCKED；Gitea/PG/SSH/持久化 NOT_RUN |
| [lifecycle-commands.json](lifecycle-commands.json) | stop/down/status 对空任务项目执行成功；真实服务启停 NOT_RUN |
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

当前 Engine 版本差异与安全依据见 [Docker 29.9.3 官方公告](https://docs.docker.com/engine/release-notes/29/#2993)。未升级共享 Desktop 或关闭门槛。补丁与供应链复核满足后才运行实际平台和 [运行探针](../../../../infra/platform/verify_runtime.py)，结果必须重写为真实状态，不沿用静态/替身通过。SSH 与未覆盖写入口仍关闭，后续受控开放需相应实验/评审。

A 维护的根 README/公共提示词仍是合入前的旧状态；B 未越权改它们。`coordination.patch` 可由维护者在接受该实现时应用，须随新基线复查，不能把该提议当作已授权修改。
