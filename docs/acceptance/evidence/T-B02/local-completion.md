# B02 本机完成情况

2026-11-09（Asia/Shanghai），Engine29.9.2 / Compose5.6.1，任务分支 `codex/T-B02-qwqwq397-controlled-platform`，Draft [PR #15](https://github.com/herspacefly/LuoJiaKaiYuan/pull/15)。已完成当前机器、现有访问权限和可取得上游材料下的 B02 实现与验证；整个任务未标 Done。这里不承接 B03/B04/C02/C07/B08 等后续功能。

| B02 本机工作 | 实际结果与证据 |
| --- | --- |
| 官方镜像锁、独立秘密/业务角色/卷、资源与关闭入口 | 三个镜像摘要重查通过；77项单元/协议替身通过，见 images.json / checks.json |
| HTTPS/URL/健康、数据库不可公开访问、实际容器参数 | PASS；唯一回环127.0.0.1:8443，见 runtime.json / deployment.json |
| 停启及重建持久化 | stop/up实测记录保留；本轮重新执行down/up后临时DB行/卷文件保留并清理成功，见 lifecycle-commands.json / runtime.json |
| 原生账号、C/D身份和连接材料 | 运维账号+两个非管理员受限测试账号；C/D仅read:user Token；匿名/错误Token401、正确身份200；重建后ID/凭据字节不变且Token仍有效，见 onboarding.json |
| 原生登录/退出 | 精确同源登录；错误密码不建立会话；跨站登录/退出403；正确用户页面；退出后旧Cookie重放失效，见 session.json。使用真实HTTP客户端，未运行人工浏览器验收 |
| SSH传输/鉴权 | 相同锁定镜像、独立临时实例：正确密钥/用户成功且无shell，错误客户端密钥拒绝，错误服务端公钥拒绝；临时项目清理通过，见 ssh.json。主实例SSH仍关闭 |
| 本机可取得的供应链材料 | 780条组件记录：Gitea457/PG144/Caddy179；332个唯一Go模块均取得经h1绑定的许可材料；Gitea内嵌410节notice，见 supply-chain.json |
| 上游SBOM/Provenance | PG/Caddy已从锁定index读取并核对descriptor/blob/statement subject；SPDX包条目分别204/188。Gitea查询未返回发布者SBOM，保留本机清单；摘要绑定不代表可信签名 |
| 可验证的发布归档签名 | Caddy Sigstore指定发布者/issuer/透明日志验证通过，部署二进制一致，错误身份与篡改被明确拒绝，见 caddy-signature.json。仅覆盖应用二进制 |

## 真正剩余条件及接续方式

1. **完整 OCI 镜像可信发布者链未建立。** 已查官方锁定index/platform的referrers和传统cosign签名tag；PG/Caddy返回空列表/404，Gitea相关HTTP查询403，不能据此断言所有签名不存在。Docker当前CLI无`docker trust`，上游亦在退役DCT。需要可绑定三个固定OCI摘要的上游签名、可信身份/公钥或bundle；取得材料后仍可在本机继续验签，无须升级Docker来代替它。见 signature-investigation.json；不能自行签名充当原发布者签名。
2. **正式核心采用、供应链完整性/许可独立复核及非作者领域意见。** 已准备组件版本、许可原文哈希、SBOM及来源收据供审查；仍需对手工vendored文件/构建资产/文件级义务、Gitea缺少发布者SBOM等差异作判断。A协调采用结论，C/D核对接入/安全，不由实施AI代签。若审查发现代码缺陷，仍由任务AI修复，不能将“待评审”解释为拒绝后续修复。
3. **真实第二端/获准网络尚无。** 当前仅本机回环实例；已给出地址、CA指纹、角色、只读身份接口、内部业务库、秘密注入与隧道模板。需要真实第二台客户端和获准的主机/网络后才能验跨机，不能用本机HTTP测试冒充。无需现在开放公网、防火墙或分发管理员材料。

## 与后续任务的边界

B03继续仓库clone/push、协作和角色ACL演示；C02继续分页/撤销/越权等Token/API验收；B04提供独立执行节点，C07/B08验证接收与最终ref。它们是实际开发/集成工作，不全是“别人点验收”。B02不以这些后续任务全部完成作为本机传输/身份准备的前置，也不提前开放正式写入口。

OAuth/Webhook配置依赖对应接口/回调需求；Runner、扫描、模型、生产TLS、一致备份/空白恢复、升级回退本轮未部署或验收。主平台保留healthy，访问与账号使用见 [onboarding](../../../../infra/platform/onboarding.md)。原D03工作副本已有workflow改动未改动。
