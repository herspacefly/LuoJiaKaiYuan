# T-C03 单服务器会话与权限交付

2026-11-15（Asia/Shanghai）。被测源码 `e58e02554a8dab45a6e542143066d1255aef567a`；依赖 A05/C01/C02/C07 的已合并交接。当前实现与真实临时联调已交付，非作者身份/权限和部署领域评审待取得；不标 Done、不冒签 B/D、不自批自合。C01 正式冻结与 C07 完整可信合并 NO_GO 边界保留。

| 层级 | 本次结果 | 可核验材料 |
| --- | --- | --- |
| 本地单元/HTTPS协议替身 | 39项 PASS；真实 Authlib/Flask-Session/SQLAlchemy，身份提供方为明确替身 | [local-tests.txt](local-tests.txt) |
| C02 原客户端回归 | 44项 PASS；未修改 C02 源码 | [c02-regression.txt](c02-regression.txt) |
| 真实服务/原生OAuth/API/PG | 50项检查 PASS，含资源/配置/数据库和身份权限检查 | [real-integration.json](real-integration.json) |
| 临时资源销毁 | 容器/网络/卷均无残留、临时凭据目录删除；原三个 B02 容器 ID 保留 | 真实报告 cleanup=PASS、original_containers_preserved=true |
| 原平台收尾只读核对 | 原 Caddy/Gitea/PostgreSQL 三容器仍 healthy，最终临时项目标签无容器/网络/卷 | Workbench 会话收据，见 PROGRESS.md |
| 交付与源码绑定 | 产物存在、格式、AST/JSON、被测源码与锁定文件SHA256/Git内容、交接Schema | [delivery-check.json](delivery-check.json) |
| 非作者身份/权限/部署评审 | NOT_RUN / PENDING | [BLOCKED.md](../../../planning/ai-handoffs/T-C03/BLOCKED.md) |

真实环境：ECS同机、Python3.12.16、B02锁定Gitea28.3.0/PostgreSQL17.11/Caddy2.11.9镜像摘要；C03 使用真实回环 HTTPS WSGI监听和临时 Caddy 签发的localhost证书，Gitea原生网页登录/授权同意页及正式API，独立集成库/角色。不是对现有B02平台开启OAuth或用户写入口，也没有安装长期系统服务。数据库无发布端口，操作者连接该次临时项目专属internal bridge；实例、镜像、受测源码和配置摘要在报告逐项保存。

已验证：三位真实临时账号的授权码/PKCE/回调与单次重放、原生只读OAuth令牌写操作403、reader私库正控、outsider/匿名/伪身份头拒绝、原会话在仓库撤权后404、Gitea中删除实际OAuth应用后原token/session401、CSRF缺失/跨源403、正确退出204与之后401、真实Gitea停止后C03拒绝503。权限正反例不以替身替代。

39项本地检查另外覆盖错误state、过期state、跨浏览器state、重复回调参数、错误PKCE/CA、显式宽scope拒绝、scope省略按原请求处理、会话ID轮换和Cookie属性、令牌加密/refresh_token不落盘、主身份变化、过期授权、错误仓库绑定、只读写拒绝、旧Cookie重放、实例/client变更、provider故障仍可退出、数据库角色配置拒绝和幂等迁移/重启持久化。

[失败与修复](development-failures.json)及[history](history/)保留初始库模型冲突、发行制品哈希差异、UID映射、internal bridge与授权表单错误；最后成功报告没有覆盖历史失败。仅允许精确版本的官方PyPI wheel哈希，未跳过测试、关TLS或放宽权限。

复跑安装、服务配置/迁移/恢复及单元/真实命令见[服务说明](../../../../services/integration/c03/README.md)。正式身份/权限与部署领域评审由A协调B/D对被测源码与当前PR后续改动核对；作者只提供事实，不伪造独立结论。C04可复用require_repository逐对象授权，不能把本次会话验证外推为任务/历史报告或最终ref已实现。
