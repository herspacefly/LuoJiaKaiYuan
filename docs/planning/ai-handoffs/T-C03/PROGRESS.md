# T-C03 进度

1. 目标：单服务器受限演示的 Gitea OAuth2、服务端会话、CSRF、ACL 与撤权。
2. 范围：services/integration/c03、C03 契约/证据与本目录，不实现 C04/C08。
3. 基线：9e0d081；A05/C01/C02/C07 已完成，C01 正式冻结与 C07 NO_GO 边界保留。
4. 实现：Flask/Authlib S256 PKCE、原子一次性 state、Flask-Session/CacheLib、加密令牌和独立集成库。
5. 不接受客户端身份，不缓存跨请求权限，不建立密码库，不写 Gitea 表。
6. 首轮：32 测试中 31 个初始化错误，定位 Flask-Session 动态 SQLAlchemy 模型重复注册；换成熟 CacheLib 后端后 32/32 PASS。
7. 正在准备独立临时 Gitea/PostgreSQL/Caddy 真实 OAuth/ACL 与失败关闭验证。
8. 独立评审尚未取得，当前不标 Done，不自批自合。
