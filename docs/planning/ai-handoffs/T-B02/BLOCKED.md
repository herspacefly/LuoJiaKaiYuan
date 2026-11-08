# T-B02 剩余条件

2026-11-09：现有机器及可取得材料下的本机实现/验证已完成，服务保留healthy。Engine29.9.2可完成本轮，未升级Desktop。真实结果见[完成清单](../../../acceptance/evidence/T-B02/local-completion.md)；不能标整个B02 Done，也不能说后面全是他人的验收。

- **上游材料/信任链**：完整OCI发布者签名尚未建立；官方index/platform的签名发现和查询限制已记录。PG/Caddy摘要绑定SBOM/Provenance已取得，Gitea发布者SBOM未返回；Caddy应用归档签名已通过但不覆盖OCI。需要上游可信签名/身份或bundle后继续本机验签，不靠Docker版本或自签替代。
- **正式采用与独立复核**：组件/许可材料已备齐到可得范围，仍需A协调核心采用、C/D非作者接入/安全领域意见，以及依赖完整性/许可义务复核。实施AI不代签；反馈中的代码缺陷继续由AI修复。
- **真实跨机条件**：本机账号、最小Token、CA指纹/注入位置/连接清单已给出；缺真实第二端及获准主机/网络，跨机尚未实测。完整五类仓库角色、OAuth/Webhook、独立执行区和仓库接收链由对应后续任务开发/联调。

原生登录/退出、错误密码/跨站拒绝/旧Cookie失效以及隔离临时实例SSH鉴权已PASS，不能继续列为本机未做。主实例SSH和仓库写入口仍关闭；clone/push与权限演示属B03，接收/最终ref属C07/B08，不要求下游全部完成才承认B02传输证据。

原任务分支/Draft PR #15；implementation_ready=true / integration_ready=false / acceptance_ready=false。只读自身份接入可用，完整跨服务/跨机与写链路未通过。当前认证JJLR7；未自批自合或冒用其他成员。
