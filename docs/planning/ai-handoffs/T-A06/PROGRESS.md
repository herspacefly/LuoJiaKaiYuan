# T-A06 进度

1. 目标：单服务器固定受审无害样例的核心/CI演示、分项验收和真实交接。
2. 顺序：核前置/版本 → 复用驱动与计划 → 临时实例实测 → 修复 → 独立复核 → 原PR交付。
3. 开工基线：ef56f01，默认分支ZhiXieYunShu(Zhang)；当前同步中已发现C04合并57dc102。
4. 分支/PR：codex/T-A06-herspacefly-controlled-demo，[PR #24](https://github.com/herspacefly/LuoJiaKaiYuan/pull/24)，继续原处。
5. 源码：核心58f40fa、D02最终602ac91、CI最终3525f3c；离线核验器修复652227c。
6. 写入：T-A06证据/三份交接、公共任务入口与阶段结论、用户已授权的B/D必要配套修复。
7. 实测：B03 15、C02 14主+6故障代理、C03 53、D02 174；CI六场景+两准入反例PASS。
8. 归属：四核心分别临时实例；CI每作业新容器/tmpfs；后启动的C04实例原样保留。
9. 风险/边界：C07完整可信合并NO_GO，trusted_luojia_ci未签发，扫描/AI NOT_RUN。
10. 验收入口：acceptance.json绑定真实报告，源码与证据分别由非作者复核；发布结果另记实际回执。

## 执行记录

2026-11-15开工核对origin的fetch/push为唯一协作仓库、分支/工作区/真实产物；当时公共基线ef56f01包含19项Done。接收六正式前置B03/B04/C02/C03/D02/C07及展示输入B05；B05未加入M2正式前置。依赖PR/SHA、评审来源、83份文件核验见evidence/T-A06/dependencies.json。

先完成plan、可复用核心驱动、固定CI步骤/清单、严格报告阅读器和Workbench采集器。默认只读，真实写入需显式开关、精确干净源码、可信固定输入及当次准入。首次源码58f40fa实测B03/C02/C03通过，D02本机匿名contents=500、服务器root临时DB启动失败，CI在PR精确候选排队处失败；旧FAIL汇总保持原字节，先交Draft PR #24。

用户后续明确授权全部必要修复与交付，见evidence/T-A06/user-authorization.md。原跨目录阻塞解除；本任务AI持续修复，未让成员补代码：

- D02：root挂载准备先检查新私有路径及固定9文件，再对同FD调整为UID1000，保留0700/0600，拒绝链接/FIFO/宽权限。5xx仍失败，只导出固定分类/摘要。离线jsonschema导入与运行时174格完整覆盖校验分离，隔离解释器回归证明不跳检查。
- 服务器OpenSSH8不支持-Y，现代keygen/库来自已锁定Gitea镜像，摘要归档、仅进程PATH注入；哈希锁依赖装在任务私有Python3.12 venv，未动系统包/共享Python。最终602ac91在root实跑174/174、exit0、清理PASS；UID1000本机另174/174通过。历史API500未再现，不称根因已修。
- CI：精确候选有界等待；临时控制面专网/容器先保存ID、按双标签/名字/ID验证后清理，改名不伪报空；专用loopback ingress桥与job networknone分开；真实PR重复opened/synchronized事件经原生队列诊断后，改为PR前正30秒阻塞排空准备事件；固定build context两文件显式0644，022/077下同镜像886，控制目录0700/配置0600。未降低唯一候选/预期镜像/清理要求。
- 传输：只启动一次后台远端任务，短时只读轮询；未知完成保留FAIL，不重提作业。最终3525f3c的同一PID于14:31完成suite0/after0、6+2和镜像886均PASS。原FAIL和只读恢复收据分别保留在ci-release与ci-release-collected。
- 时间/归属：准入用原before实际mtime14:29:35、显式pre_execution并绑定字节；原after14:31证明结束清理。C04实例14:33:46才启动，后续原始清单保留，不删除/抹除或宣称共享主机当下全空。10个本任务Compose项目及精确最终CI实例/专网只读查询无残留。

非作者review_finish复核38份源码、实际执行86项A06测试；此前独立Runner224、D0245项回归保留。最后发现离线验收器把audit动态核验时间参与全量相等比较，RED复现后独立验证时间合法/新鲜/晚于采集，其他所有字段仍严格一致，新增12回归通过，不需重跑无变化的真实平台源码。

最终索引acceptance.json逐项绑定实际成功子报告，不把旧失败集合改绿。最终证据复核另见acceptance-review.json/.md；非作者AI批准不冒签B/C/D人类或GitHubApprove。三层状态与实际PR发布/合并以handoff及发布回执为准。

同步时发现C04 PR #25已合并为57dc102，使用merge同步公开任务分支，保留其任务记录，不重写公开历史。合并方式采用merge保留58f40fa/e37cd22/602ac91等实测及历史失败原始Git对象，便于从默认分支重新核对；不更改远端配置或删除任务分支。最终命令/结果与提交回执以证据目录为准。
