# T-B02 证据与复跑

2026-11-09：本机受控平台运行、账号/只读身份、原生会话与临时实例SSH鉴权已有真实证据；整个B02未标Done。当前源码SHA及分层就绪状态见[交接](../../../planning/ai-handoffs/T-B02/handoff.json)，剩余条件逐项见[本机完成清单](local-completion.md)。开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`。

| 记录 | 实际范围 |
| --- | --- |
| [images.json](images.json) | 官方tag/index/amd64摘要匹配，不等于发布者签名 |
| [checks.json](checks.json) | Compose静态、77项单元/协议替身、shell/差异检查及输入哈希 |
| [environment.json](environment.json) / [docker-version-assessment.md](docker-version-assessment.md) | Engine29.9.2、API1.56、Compose5.6.1及版本适用性；没有29.9.3功能最低要求证据 |
| [compose-offline.json](compose-offline.json) | 早期独立Compose5.7.0静态记录，不当当前部署 |
| [proxy.json](proxy.json) | 真实原生Caddy/合成上游，27条路径/来源正反例、TLS、回环监听及错误CA拒绝 |
| [runtime.json](runtime.json) / [deployment.json](deployment.json) | 真实容器权限/资源/网络/端口、HTTPS、数据库隔离及down/up临时数据保留；清理成功 |
| [lifecycle-commands.json](lifecycle-commands.json) | 前轮stop/up、停止时verify非零失败/恢复成功的真实记录；本轮更强重建另见runtime |
| [onboarding.json](onboarding.json) | 本机三账号、C/D最小Token真实身份/401、CA指纹/连接材料；重建后凭据不变，无秘密值 |
| [session.json](session.json) | 真实原生登录/错误密码/跨站拒绝/退出后旧Cookie失效；非人工浏览器验收 |
| [ssh.json](ssh.json) | 独立临时项目正确密钥/用户成功、错误客户端密钥与服务端公钥拒绝；已清理，主实例SSH未开放 |
| [supply-chain.json](supply-chain.json) | 包/二进制Go/内嵌前端及许可材料；PG/Caddy摘要绑定SBOM/Provenance；采集PASS，正式审核BLOCKED |
| [signature-investigation.json](signature-investigation.json) | 官方来源哈希收据、Gitea版本相关性、OCI签名发现结果及查询限制 |
| [caddy-signature.json](caddy-signature.json) | Caddy官方归档发布者/issuer/透明日志、部署二进制匹配和两个明确验签反例；不覆盖OCI/OS层 |
| [fixed-findings.json](fixed-findings.json) / [review.md](review.md) | 已修缺陷及单AI技术复核，不代替非作者领域批准 |
| [coordination.patch](coordination.patch) | A公共入口的可应用同步提议，未越界应用；infra父入口由B直接同步 |

已有本机`.local`复用，新副本首次初始化见[平台手册](../../../../infra/platform/README.md)。静态检查不启动服务；原生代理探针只启动自身可信合成上游：

```bash
python3 docs/acceptance/evidence/T-B02/collect_checks.py
python3 infra/platform/check_images.py --report docs/acceptance/evidence/T-B02/images.json
python3 infra/platform/check_proxy.py --install-tool --report docs/acceptance/evidence/T-B02/proxy.json
git apply --check --unidiff-zero docs/acceptance/evidence/T-B02/coordination.patch
```

真实平台就绪后逐个运行；持久化探针会短暂中断该实例，不能和同实例的其他探针同时执行：

```bash
python3 infra/platform/manage.py verify
python3 infra/platform/verify_runtime.py --report docs/acceptance/evidence/T-B02/runtime.json
python3 infra/platform/onboard.py --prepare-read-tokens --report docs/acceptance/evidence/T-B02/onboarding.json
python3 infra/platform/verify_session.py --report docs/acceptance/evidence/T-B02/session.json
python3 infra/platform/verify_ssh.py --report docs/acceptance/evidence/T-B02/ssh.json
python3 infra/platform/collect_supply_chain.py --install-go --report docs/acceptance/evidence/T-B02/supply-chain.json
python3 infra/platform/verify_caddy_release.py --install-tool --report docs/acceptance/evidence/T-B02/caddy-signature.json
```

工具仅从锁定官方发布资产安装到忽略目录，Go不构建/执行模块代码；供应链原文与缓存保留本机不随提交分发。SHA/来源收据不等于签名可信，SPDX清单不等于漏洞扫描/法律结论。Docker attestation位于[固定index的独立manifest](https://docs.docker.com/build/metadata/attestations/attestation-storage/)；先前只查运行平台manifest为空的观察已纠正。完整OCI发布者链仍未建立；[DCT退役](https://docs.docker.com/engine/security/trust/)与当前CLI能力已记录，不用自签/不可信镜像站/关闭验签替代。

没有仓库代码/CI/扫描/模型执行，未删除主实例卷，未冒签成员批准或修改远程保护。跨机、完整仓库权限/接收链、空白恢复等未执行范围见完成清单。
