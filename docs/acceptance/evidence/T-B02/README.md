# T-B02 证据与复跑

本分支交付受控配置和可执行维护/检查入口，T-B02 未 Done。开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`；被检查源码 SHA 和远端 PR 以 [交接](../../../planning/ai-handoffs/T-B02/handoff.json)为准。

| 记录 | 实际范围 |
| --- | --- |
| [images.json](images.json) | 三个官方候选 tag/index/linux-amd64 摘要匹配；不是签名/SBOM或无漏洞证明 |
| [environment.json](environment.json) | 接续现场 WSL Docker CLI/Engine 不可用；没有沿用原 PR 的 Engine 29.9.2 快照 |
| [checks.json](checks.json) | 官方独立 Compose 5.7.0 静态、49 项单元/协议替身、shell 与差异检查及输入 SHA256 |
| [compose-offline.json](compose-offline.json) | 独立 Compose 官方资产 SHA256、配置检查命令和范围；不连接 Engine |
| [proxy.json](proxy.json) | 原生 Caddy 真实配置/回环监听/TLS、13 条路径及不受信 CA 反例；上游为合成服务 |
| [docker-version-assessment.md](docker-version-assessment.md) | 用户追问后的功能/候选安全门槛区分及上游补丁适用性；无 29.9.3 功能最低版本证据 |
| [runtime.json](runtime.json) | 本次 Engine 不可达，真实部署 BLOCKED；Gitea/PG/SSH/持久化 NOT_RUN |
| [lifecycle-commands.json](lifecycle-commands.json) | 原 PR 的历史结果：stop/down/status 对空任务项目执行成功；本轮未重跑，真实服务启停 NOT_RUN |
| [fixed-findings.json](fixed-findings.json) / [review.md](review.md) | 已复现缺陷与修复、AI 技术复核，非人的独立领域批准 |
| [coordination.patch](coordination.patch) | 根入口/公共提示词及 infra 父入口旧状态修复提议，未应用 |

从仓库根复跑本地部分（新副本先按[平台手册](../../../../infra/platform/README.md)初始化；不会启动 Compose 平台）：

```bash
python3 docs/acceptance/evidence/T-B02/collect_checks.py --standalone-compose
python3 infra/platform/check_images.py --report docs/acceptance/evidence/T-B02/images.json
python3 infra/platform/check_proxy.py --install-tool --report docs/acceptance/evidence/T-B02/proxy.json
git apply --check --unidiff-zero docs/acceptance/evidence/T-B02/coordination.patch
```

`check_proxy.py --install-tool` 只安装已锁的官方 Caddy 工具，在临时回环端口使用可信合成上游，结束关闭自身进程；不执行上传内容。发布包校验为 SHA512，二进制本地锁为 SHA256，工具签名未验。生产 TLS/真实 Gitea 的链路结果不沿用此报告。

本次先按平台手册下载摘要锁定的官方独立 Compose 5.7.0，`--standalone-compose` 仅执行静态模型检查，不安装第二套 Engine。WSL Docker 不可用时，镜像 manifest 可用现有 Desktop 的 `docker.exe buildx imagetools inspect <tag> --format '{{json .Manifest}}'` 查询；本轮该入口只有 Gitea 成功，Docker Hub 两项失败；随后用官方 Docker Hub Registry HTTPS API 成功查询 PG/Caddy，Gitea 使用已成功的 Desktop CLI；三项 index/amd64 描述符和镜像层均已核对，实际传输和先前失败保存在 images.json，未使用替身或第三方镜像站。原生 Caddy 检查使用同一锁定的真实工具与合成上游。

本次 Engine 端点不可达，原 PR 的版本差异和安全依据仍见 [Docker 29.9.3 官方公告](https://docs.docker.com/engine/release-notes/29/#2993)。未升级共享 Desktop 或关闭门槛。启动现有 Desktop、启用当前 Ubuntu 的 WSL integration，复查真实 Server、补丁与供应链后才运行实际平台和 [运行探针](../../../../infra/platform/verify_runtime.py)，结果必须重写为真实状态，不沿用静态/替身通过。SSH 与未覆盖写入口仍关闭，后续受控开放需相应实验/评审。

A 维护的根 README/公共提示词仍是合入前的旧状态；B 未越权改它们。`coordination.patch` 可由维护者在接受该实现时应用，须随新基线复查，不能把该提议当作已授权修改。
