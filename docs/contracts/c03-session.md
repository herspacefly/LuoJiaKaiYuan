# C03 会话与当前仓库权限接口 v1

本轮单服务器受限演示实现，技术评审与负责人专项授权结项见[C03证据](../acceptance/evidence/T-C03/README.md)；源码位于 services/integration/c03，未长期部署到现有平台。复用 C01 账号和错误边界、C02 有界 TLS REST 客户端，保留 C07 完整可信合并 NO_GO。本契约不冻结 worker、任务、报告或最终 ref 协议。

| 方法与 /platform/api/v1 下路径 | 行为 | 安全约束 |
| --- | --- | --- |
| GET /health | 200 最小存活 JSON | 不创建匿名会话，不泄漏配置 |
| GET /readiness | schema v1 与有效Gitea版本响应200，否则503 | 不复用缓存成功 |
| GET /auth/login | 302至固定 Gitea 授权端点 | 不接受 next/回调等参数；精确scope、S256、300秒绑定state |
| GET /auth/callback | 消费state与code，302到固定session路径 | 精确 origin/path；state原子单次消费；无代理身份；非法state400、实际授权失败401、依赖/TLS故障503 |
| GET /session | 200 user_id/csrf_token | 原token重验/user，错误401/503；不返回OAuth token |
| POST /auth/logout | 204并删除服务端授权 | 当前会话、精确Origin与X-CSRF-Token；错误401/403 |
| GET /repositories/{id}/access | 200 repository_id及pull/push/admin布尔值 | 稳定repo ID绑定，每次重验/user和仓库权限；跨库与不存在统一404 |

错误统一 `{"error":{"code":"UNAUTHENTICATED","request_id":"..."}}`，不包含原始上游响应、URL、Cookie、密码或token。错误码按 README 所列。响应 no-store/no-referrer/nosniff、CSP default-src none；Cookie __Host-c03、Secure/HttpOnly/SameSite=Lax、Path=/、无Domain，OAuth跨站GET回调可携带会话。

C04 使用 Python `require_repository(repository_id, write=False)`：先从服务端对象记录读取绑定 repository_id，再授权；不得信任浏览器传入另一个库ID来绕过旧对象绑定。读取历史报告也必须逐次授权；写操作另需 write=True 与 CSRF。worker/event 身份不使用用户 Cookie。无权库存在性不从结果/错误中泄漏。

B 对接：精确 HTTPS origin/回调、公开CA路径、独立 integration DB用户/网络、服务私有0700会话目录；OAuth应用只读user/repository，无admin/all、不持有平台管理或模型钥匙。权限撤销生效以每次实际REST检查为准；不在服务缓存成功，也不自动刷新已撤销授权。升级/恢复后清会话和grant，拒绝恢复旧许可。
