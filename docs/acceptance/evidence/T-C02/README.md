# T-C02 API 客户端与探针证据

日期2026-11-08（Asia/Shanghai）。作者：C角色Codex，当前连接账号以实际PR为准；独立评审未取得。本轮仅C02客户端/探针实现与合成测试，不是W1设计任务；A05/C01开发前置已在远端满足，B02真实交接尚不存在。

输入远端默认分支 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，tree `d67c0eb9c0715a8c4fa0898479d91d6bc0cd1737`；200 blob逐一Git SHA一致。旧主工作区C02四份暂存核查文件保留，本次使用独立C02-current副本和任务分支；旧核查中“A05未完成”的条件已过时。Git HTTPS fetch认证失败，未继续重试；已认证GitHub连接器读远端，发布时只用远端父提交增量，不推本地导入历史。

运行命令与限制见 [服务说明](../../../../services/integration/README.md)。客户端实现/测试全部位于C所有的services/integration，未修改D共享tests、A公共任务表、C01正式契约或B部署目录。没有运行依赖新增，pyproject dependencies=[]；没有依赖安装/锁更新、框架采用、迁移或服务部署。

| 检查 | 结果/证据 | 含义 |
| --- | --- | --- |
| `PYTHONPATH=services/integration python3 -m unittest discover -s services/integration/tests -v` | PASS，37测试，退出0；protocol-tests.txt | 单元/内存协议替身/本机HTTP传输替身；不是真实Gitea |
| 新增测试记录器引用错误的首次失败 | initial-test-failure.txt | 37测试中1 ERROR，记录器包裹transport后测试引用calls错误；修正原始记录器引用，保留全部反例后通过 |
| CLI未具备真实B02时拒绝执行 | gate-check.json | 测试前置检查，不发网络请求；不是AC-API真实失败/成功 |
| Gitea PAT/page/limit/Link/total官方依据 | https://docs.gitea.com/development/api-usage/ | 本轮核对正式文档；具体安装版本仍以B02 swagger为准 |
| JSON/TOML、完整handoff Schema、相对文件链接/格式、暂存差异 | 见verification.json | 本任务静态检查，不宣称运行平台 |
| 真实分页/只读写拒绝/撤销/私库/上游故障/限流 | NOT_RUN | 缺B02 URL/API/精确版本、临时身份安全配置、已知ID清单及受控故障/限额条件 |
| B/D非作者评审 | NOT_RUN | 待明确交付SHA上的真实结论，不自批自合 |

测试含分页遗漏/重复/total变化、短页被服务端钳制、恶意next/redirect、Token仅header且每次重取、401/403/404不重试、GET有界恢复/POST不重试、Retry-After日期/长等待/非法值、超大/非JSON/重复JSON key、私库不存在不能冒充ACL拒绝、不同账号不能冒充scope对照、只读写意外成功判FAIL、缺B02/测试写入授权/撤销前记录不放行。所有Token为公开合成字符串，仅用于本机替身。

源代码SHA/PR、前序source SHA及分层状态见 [handoff](../../../planning/ai-handoffs/T-C02/handoff.json)。implementation_ready=true，integration_ready=false，acceptance_ready=false；不得记Done。真实探针只在指定临时库创建唯一标记tag，无自动删库/撤销权限或管理钥匙。测试本机临时HTTP服务器和临时目录已由测试关闭/清理，无真实平台数据操作。
