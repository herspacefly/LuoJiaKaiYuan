# ADR-0003：B02 受控本机核心基线

- 日期：2026-11-09，Asia/Shanghai。
- 范围：B02 的真实启停、健康、TLS/SSH/URL、独立凭据/数据库/卷、持久化及 C/D 本机接入准备。不是完整产品、生产部署或开放用户仓库写入的批准。
- 决策执行：当前用户明确委托 AI 完成 B02、继续 PR #15、自主合并和清理本任务对象；依据见[授权记录](../acceptance/evidence/T-B02/user-authorization.md)。非作者 AI 已完成平台与安全技术复核；不代签 C/D 人类意见。

## 采用内容

采用现有 Gitea 28.3.0 rootless、PostgreSQL 17.11-bookworm、Caddy 2.11.9 的受控本机组合，精确官方 index/linux-amd64 摘要以 [images.lock.json](../../infra/platform/images.lock.json)为准。组件没有替换，沿用已接收的 A03/B01 候选；本次将已经实测的三组件确定为 B02 开发基线，不替其他运行时、接口、Runner 或扫描 profile 冻结版本。

现场为 Docker Desktop 4.98.0、Engine29.9.2/API1.56、Compose5.6.1。Desktop 更新不会自动意味着 Engine 版本相同升级；不再用候选补丁号冒充 B02 功能最低要求。沿用已授权的关闭写入维护 profile，保留 Engine 平台/API、CPU/内存/PID、seccomp、Swarm inactive 和实际容器权限/挂载/网络检查；补丁适用性与边界见[版本评估](../acceptance/evidence/T-B02/docker-version-assessment.md)。

只发布 `127.0.0.1:8443`，PG 与 Gitea 内部 HTTP 不发布宿主端口。登录/退出及自身身份只读 API 有精确路径和来源限制。主实例 SSH、注册、仓库创建/导入/编辑/合并、上传、Actions、Packages、LFS 等未覆盖入口保持关闭。SSH 正向/错误密钥/错误服务端公钥在独立临时项目实测，验证传输与鉴权，不冒称仓库 clone/push 已验收。

## 已执行的审核与保留限制

三个官方 tag/index/平台摘要已重新核对；镜像中包/Go/前端清单、许可材料及 PG/Caddy 摘要绑定 SBOM/Provenance 已收集。Caddy 官方发布归档的指定发布者、issuer、透明日志和部署二进制匹配已重新验签，并验证错误发布者和篡改拒绝。

完整 OCI 发布者签名仍未建立，Gitea 发布者 SBOM 未返回，文件级依赖完整性/许可义务及生产漏洞认可没有据此全部通过。不能将这些 UNKNOWN/BLOCKED 数据改成 PASS。原始 B02 要求审查来源/安装物并锁定摘要，没有要求三个上游都必须提供同一种完整 OCI 签名。当前委托范围内，允许使用已锁定、已审材料的官方镜像完成本机受控开发；不分发镜像、不接用户仓库内容或执行作业，保留上游通知/许可。生产、镜像再分发和开放写入前仍须重新处理这些供应链限制，不能引用本 ADR 自动放行。

本次非作者 AI 评审是真实技术复核，不是具名 C/D 人类签署。用户的自主合并授权也不是伪造 GitHub Approve。验收逐项见[完成记录](../acceptance/evidence/T-B02/local-completion.md)。

## 后续边界

B02 可以 Done；跨机第二端仍 NOT_RUN，各人独立 clone/生成凭据/本机复现和当前只读身份包可供接续。B03 的仓库与角色 ACL、C02 的完整 API/撤权、B04 的独立执行、C07/B08 的接收/最终 ref、生产 TLS、CI/扫描/模型、B06/B07 恢复升级均不在本次完成声明内。不能把下游依赖倒置成 B02 的启动前置，也不能把 B02 Done 当成这些任务通过。
