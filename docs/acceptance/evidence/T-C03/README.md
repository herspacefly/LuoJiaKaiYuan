# T-C03 单服务器会话与权限交付

2026-11-15（Asia/Shanghai）。修复后被测源码 `d9b64a89021c082f5f07b4ac2766a711608ae017`，依赖A05/C01/C02/C07已合并，见[前置核验](dependencies.json)。PR #23已合并为99be61d，原C03任务分支/工作目录已精确清理，见[收尾记录](closeout.json)。本次PR评审发现的问题已在原PR修复，并完成真实复验；按[负责人专项授权](user-authorization.md)完成本轮受限演示的技术评审与结项。评审与修复均由当前会话执行，不冒签B/D人类批准，详见[评审](review.md)。

| 层级 | 本次结果 | 可核验材料 |
| --- | --- | --- |
| 本地单元/HTTPS协议替身 | 44项PASS；身份提供方为明确替身 | [local-tests.txt](local-tests.txt) |
| C02客户端回归 | 44项PASS；未修改C02客户端 | [c02-regression.txt](c02-regression.txt) |
| 真实Gitea/HTTPS/PG | 53项PASS；原生授权码/PKCE/同意页与正式API | [real-integration.json](real-integration.json) |
| 评审修复 | 非ASCII输入400/403、畸形就绪数据503、OAuth依赖故障503；原代码先验证失败，再修复通过 | [review.md](review.md)、[review-red-tests.txt](review-red-tests.txt) |
| 临时资源清理 | 新建项目容器/网络/卷为空；原平台3容器健康；本次服务器源码/依赖/凭据目录已删除 | [server-cleanup.json](server-cleanup.json) |
| 交付与源码绑定 | AST/JSON/格式、SHA256/Git对象及交接Schema；Squash后可用历史bundle在临时副本核验 | [delivery-check.json](delivery-check.json)、[task-history.bundle.base64](task-history.bundle.base64) |

真实环境为ECS同机、Python3.12.14、B02锁定Gitea28.3.0/PostgreSQL17.11/Caddy2.11.9镜像。C03使用真实loopback HTTPS监听、Caddy签发的测试证书、独立integration数据库/角色；数据库不发布端口。测试仅对本轮新建的固定无害临时实例，不修改现有B02平台，也未安装长期系统服务。

真实检查包括：3位临时账号登录和同意、单次回调重放、只读OAuth令牌写403、reader正控与outsider/匿名/伪身份头拒绝、原会话撤仓库权限404、删除实际OAuth应用后原token/session401、CSRF缺失/跨源403、正确退出204、Gitea停止后session/readiness503，以及故障期间退出204后原会话401。

历史ECS的50项报告保存在[real-v6.json](history/real-v6.json)。本次WSL/Docker Desktop因宿主不能直连内部DB网络而失败，见[失败报告](history/review-wsl-bridge-failure.json)；资源清理PASS后改用Workbench独立临时实例，不以旧报告代填。原开发失败与修复仍保留在[development-failures.json](development-failures.json)及history中。

安装、迁移/恢复、TLS/私有目录与检查命令见[服务说明](../../../../services/integration/c03/README.md)。C04按对象绑定repository_id逐次调用require_repository，B按真实演示环境配置服务身份、TLS和独立库。C01其他协议冻结、C07完整可信门禁NO_GO、C04任务/历史报告、C08最终ref及整体AC-AUTH/AC-PLATFORM不因本次会话分项通过而完成。
