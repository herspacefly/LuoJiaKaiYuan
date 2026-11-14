# T-C03 进度

1. 目标：单服务器受限演示的 Gitea OAuth2、服务端会话、CSRF、ACL 与撤权。
2. 范围：services/integration/c03、C03 契约/证据与本目录，不实现 C04/C08。
3. 基线：9e0d081；A05/C01/C02/C07 已完成，C01 正式冻结与 C07 NO_GO 边界保留。
4. 实现：Flask/Authlib S256 PKCE、原子一次性 state、Flask-Session/CacheLib、加密令牌和独立集成库。
5. 不接受客户端身份，不缓存跨请求权限，不建立密码库，不写 Gitea 表。
6. 首轮：32 测试中 31 个初始化错误，定位 Flask-Session 动态 SQLAlchemy 模型重复注册；换成熟 CacheLib 后端后 32/32 PASS。
7. 正在准备独立临时 Gitea/PostgreSQL/Caddy 真实 OAuth/ACL 与失败关闭验证。
8. 独立评审尚未取得，当前不标 Done，不自批自合。

## 2026-11-15 本轮交付

- 被测源码：e58e02554a8dab45a6e542143066d1255aef567a；本地39项检查、C02的44项回归通过。
- ECS真实独立实例：50项检查PASS，含原生登录/同意、PKCE、真实HTTPS会话、只读scope写拒绝、权限/原应用授权撤销、跨库和故障拒绝；报告与配置/镜像/源文件摘要见 real-integration.json。
- Workbench普通exec一度超时/连接关闭，新建会话s-28guvqgtd18jd83pb后恢复。SSH备用hostkey变化未绕过；全部后续操作仍经认证Workbench。
- 首次启动失败由root/UID1000私有文件权限导致，迁移连接失败由internal网络端口发布导致，原生授权表单路径/按钮值修正；历史证据保留，最终源码全部复验。
- 原三个B02容器收尾读取均healthy：luojia-b02-28e4378a-caddy-1、gitea-1、postgres-1；最终临时项目luojia-c02-de51a64da59b的容器/网络/卷标签查询均为空。
- 本轮不安装长期系统服务，不开启原平台用户写入口；部署模板由B审查、C04消费逐次授权接口。
- 只缺非作者身份/权限与部署领域评审，acceptance_ready=false；推送任务分支与Draft PR，不直推默认分支、不自批自合。

## 发布与最终核对

- 当前PR：https://github.com/herspacefly/LuoJiaKaiYuan/pull/23，真实Draft，作者PYbCu，目标ZhiXieYunShu(Zhang)。首次发布head1557400；被测源码仍e58e025，无源码变化。
- 开发期间默认分支合法合入D08，已以普通merge同步0497a55；PR相对新基线仅27项C03文件，未夹带未合并成员工作。合并后交付/摘要/Schema检查通过。
- 服务器仅本次创建的源码副本、临时依赖环境、bundle及私有诊断文件已精确删除，Workbench回执C03_OWNED_TEMP_CLEANUP_PASS；正式脱敏JSON与失败历史已下载入仓库。会话s-28guvqgtd18jd83pb已关闭。
- 分层：implementation_ready=true、integration_ready=true、acceptance_ready=false；状态draft，唯一验收阻塞是非作者身份/权限/部署领域评审。
