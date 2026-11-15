# T-C04 当前证据

状态：已实现并验证持久事件/任务与报告通道；未最终验收，禁止合并。范围仅单服务器固定受审输入演示。

| 检查层 | 实际结果 | 证据 |
| --- | --- | --- |
| C04台账/API与真实TLS套接字 | 54 PASS；Gitea/时钟替身、SQLite，4项实际mTLS | [local-tests.txt](local-tests.txt) |
| C02回归 | 44 PASS | [c02-regression.txt](c02-regression.txt) |
| C03回归 | 44 PASS | [c03-regression.txt](c03-regression.txt) |
| 一次性真实PG/Gitea/Caddy与C04 HTTPS/mTLS | 76 PASS；真实OAuth授权码、独立DB角色、并发领取/投递、撤权及历史ACL、重启后持久读取、失败关闭 | [real-integration.json](real-integration.json) |
| 当前源码与实测摘要一致性 | 运行check_delivery.py核对，不替代独立评审 | [delivery-check.json](delivery-check.json) |
| B05/D08实际作业与扫描桥接 | NOT_RUN；当前报告/容器回执为明确控制器协议夹具 | real-integration.json:c04 |
| Gitea原生自动Webhook投递 | NOT_RUN；真实HTTPS上的控制器生成签名push已测 | real-integration.json:c04 |
| 独立评审/长期部署 | NOT_RUN | 三份交接记录 |

受验源码：`2d75e353814558ee40f3b0d7e535b83fce02f333`，基线ef56f016d5b703853f68bc083c337d14c36f767b。真实环境Python3.12.16、B02锁定Gitea28.3.0/PostgreSQL17.11/Caddy2.11.9；精确镜像/逐文件SHA256/容器限制均在报告。通过Workbench执行，依赖使用--require-hashes安装；没有修改长期平台、远端权限或Gitea表。全部临时容器/网络/卷清理PASS，原服务保留。

复跑命令见[服务说明](../../../../services/integration/c04/README.md)。真实驱动只创建自己的随机project；不得把长期实例URL/令牌接到此驱动。报告逐case定义实测范围，不能把76项全称为C04业务用例，也不能把固定报告称为实际扫描。

AC-JOB/PLATFORM映射：幂等/事务/同键异体/伪签名见本地test_idempotency*、test_transactional*、test_delivery*与真实并发delivery；旧租约/fence/有界重试/取消/清理暂停见test_renew*、test_recovery*、test_retry*、test_cancel*；漏事件/规则变更/重启见test_reconcile*、test_restart*和真实postgres-restart-persistence；跨库/撤权/历史查询及依赖故障见本地ACL用例和真实c04-report-*及gitea-offline-*。时间推进、取消/超时/清理故障使用明确替身，不冒称真实CI故障。所有结果gate_eligible=false；D08单能力及缺D05情报只保留partial/unknown，不签发合并许可。

失败没有删除：real-attempt-1/2为私有分支请求漏setup认证（首次先补显式main未解决）；real-attempt-3/4/5为错误的顶层tree解析及逐步脱敏诊断，实际Gitea是commit.tree.sha。已修复生产解析与替身；real-interim-75是并发投递补强前的通过记录，当前唯一结果为real-integration.json。开发Headers元组迭代错误和首次失败保留在development-failures.json；未删测试、跳过或放宽阈值。
