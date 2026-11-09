# B02 完成与验收范围

2026-11-09，Asia/Shanghai。B02 受控本机核心平台已按原任务判据完成；本轮在 PR #15 最新贡献上独立复跑，并修复实际运行挂载/卷/网络归属检查的缺覆盖。版本/范围决定见 [ADR-0003](../../../decisions/0003-b02-controlled-baseline.md)，实际代码 SHA 与 PR 状态见[交接](../../../planning/ai-handoffs/T-B02/handoff.json)。

| 原任务判据 | 本轮证据 |
| --- | --- |
| A05 前置与来源 | A05 #11 已合入；沿用已接收 A03/B01 候选，没有把旧运行记录冒充本次结果 |
| Compose/版本摘要/配置正确 | 三个官方 tag/index/amd64 摘要重查 PASS；Compose 静态和 81 项单元/协议替身 PASS |
| 独立凭据、DB、卷与最小权限 | 实际角色非超级用户；跨库/错误密码取得真实 PG 拒绝诊断；新增实际 mount 类型/来源/RW、卷/网络 owner、network Internal 和 tmpfs/namespace 校验；runtime.json |
| 真实健康、HTTPS 与 URL | 三服务 healthy；受信 CA/主机名验证成功，错误 CA 必须明确证书拒绝；未知写路径403；runtime.json |
| SSH 传输与鉴权 | 独立临时 Gitea/PG：正确用户密钥成功且无 shell、错误客户端密钥/服务端公钥拒绝；自有临时项目清理 PASS；ssh.json |
| USR-01 账号登录/退出 | 非管理员账号真实登录；错误密码与跨站请求拒绝；原生退出后旧 Cookie 重放失效；session.json |
| 实际停止/启动和故障拒绝 | stop退出0、停止时verify必须非零、up和恢复verify退出0；lifecycle-commands.json |
| 重启/重建数据保留 | 实际 down/up 后随机 DB 行/卷文件保留并清理；账号ID/Token仍有效、私有凭据与journal字节不变；runtime.json / identity-persistence.json |
| C/D 接入准备 | 固定URL、CA指纹、两个非管理员 read:user 身份包、内部 integration DB 角色与秘密注入位置；onboarding.json / onboarding.md |
| 供应链审核 | 固定镜像和既有组件/许可/SBOM材料已核对；本轮 Caddy 发布归档验签/部署二进制匹配及反例 PASS。完整 OCI 签名仍未知，未改为PASS |
| 非作者复核与交付 | 独立 AI 技术审阅发现的 mount 缺口已先复现失败再修复；技术评审通过记录在review.md。用户明确授权自主合并/任务清理；没有冒签人类C/D |

## 保留的真实限制

B02 的本机接口/开发复现与本任务验收就绪；跨机第二端仍 NOT_RUN。主实例 SSH 与仓库写入保持关闭，SSH报告不代表clone/push。完整 OCI 发布者身份、Gitea上游SBOM缺口、文件级许可/生产供应链审核未被本次结项转换为通过。原有 supply-chain.json 的采集PASS/正式供应链审核BLOCKED仍保持，见ADR中的受控使用判断。

B03仓库协作/角色ACL、C02完整API/撤权、B04独立执行、C07/B08接收与最终ref、生产部署/公开TLS、CI/扫描/模型、一致备份/空白恢复与升级回退仍由对应后续任务交付。没有运行用户仓库代码或向模型外发源码。

三服务最终保留在当前主工作副本的私有配置与任务专属卷中。访问方式及凭据位置见 [onboarding](../../../../infra/platform/onboarding.md)，平台数据/密钥不随 Git 清理删除。合并与精确清理结果另在 PROGRESS/closeout 中记录，不把计划写成已执行。
