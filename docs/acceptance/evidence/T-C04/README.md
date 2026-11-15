# T-C04 当前证据

本轮为单服务器、固定受审无害输入演示。原分支与[PR #25](https://github.com/herspacefly/LuoJiaKaiYuan/pull/25)继续更新。

| 状态项 | 当前结果 | 依据 |
| --- | --- | --- |
| 实现 | PASS | 持久事件/任务/租约/ACL，以及真实控制器绑定、精确完成摘要与增表迁移 |
| 真实集成 | PASS | 原生Webhook、B05五条路径与D08两条正负例；独立临时Gitea/PG/账号/令牌 |
| 复核与修复 | PASS | [本轮评审](review.md)、4项权限反例与修复回归、[联合检查](delivery-check.json)；原作者记录保留历史来源 |
| 评审与结项 | 负责人授权完成 | 原head已有herspacefly批准；本轮修复经Codex复核和回归，按当前用户授权合并；未冒签修复的人类批准，见[来源](independent-review-status.json) |

当前受验源码：`a5eeb51aab93a76afb83024c03fc7d646f4ee542`。两套本轮真实报告使用同一SHA，后续仅更新说明、证据与交接。原作者自查及[review-history](review-history/checks-manifest.json)保留原报告和源码`db366a0`的历史状态，不作为当前修复通过依据。权限缺口及修复详见[review.md](review.md)。

| 检查层 | 命令入口与实际结果 | 证据 |
| --- | --- | --- |
| C04本地/协议替身与TLS套接字 | unittest discover：75 PASS；SQLite、明确ACL/时钟/daemon替身和4项真实mTLS | [local-tests.txt](local-tests.txt) |
| C02/C03回归 | 各44 PASS | [C02](c02-regression.txt)、[C03](c03-regression.txt) |
| 真实会话/持久化/协议 | verify_real.py：79 PASS，真实Gitea/OAuth/PG/HTTPS/mTLS；结果回执仍明确为该套协议夹具 | [real-integration.json](real-integration.json) |
| 真实worker/原生事件 | verify_workers.py：64 PASS、7个实际作业、5次原生自动投递 | [real-workers.json](real-workers.json) |
| 源码/证据联合检查 | 同一源码、当前逐文件摘要、容器/仓库/输入绑定及6种损坏证据拒绝：PASS | [delivery-check.json](delivery-check.json) |
| 最终依赖与运行态 | pip check通过、七个作业容器均不存在、原三个服务健康 | [final-environment.txt](final-environment.txt) |

实际命令、退出码、日志SHA256见[checks-manifest.json](checks-manifest.json)；安装、配置、迁移和复跑步骤见[服务说明](../../../../services/integration/c04/README.md)，HTTP与受信控制器协议见[契约](../../../contracts/c04-durable-tasks.md)。原三份交接位于[PROGRESS](../../../planning/ai-handoffs/T-C04/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-C04/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-C04/handoff.json)。

## 实际作业结果

| 固定样例 | 执行 | 清理 | C04覆盖/判定 |
| --- | --- | --- | --- |
| B05 success | succeeded | confirmed | partial / unknown |
| B05 failure | failed | confirmed | partial / unknown |
| B05 timeout | timed_out | confirmed | partial / unknown |
| B05 cancel | cancelled | confirmed | partial / unknown |
| B05 cleanup-failure | succeeded | failed | partial / unknown；暂停领取、实际回收确认后恢复 |
| D08 clean-first-scan | succeeded | confirmed | partial / unknown |
| D08 native-github-pat-positive | succeeded | confirmed | partial / block |

B05清理失败为真实容器加既有控制面的精确rm失败注入；清理/暂停/恢复实际发生，不称daemon真实宕机。每作业为新容器，7个inspect ID均不同；B05使用原有RPC gate/原生Runner/固定bridge与B04生命周期，D08使用原受信控制器和真实Gitleaks。普通job不持C04证书、DB、平台管理凭据或宿主socket。C04封存经控制面核验的报告摘要，真实mTLS篡改/旧fence回写均409，重复结果返回原报告。

5次Webhook来自Gitea Contents API固定提交触发的原生push事件。驱动只注册hook、写受审固定内容和登记精确SHA；Gitea自行签名并向实际TLS端点投递。短暂的准入屏障等待API返回已审候选后释放原始请求，body/签名保持原样。Gitea验证临时CA，allowlist为本次fixture网桥地址；未调用手工签名POST或hook测试投递充当此结果。另一套verify_real.py保留手工签名协议正反例，并明确标记NOT_RUN实际作业；两套用途分别记录。

D08固定packet的Git对象逐一重算OID，导入本次临时repo，再通过Gitea CreateBranch API注册根提交。C04从只读API得到当前head/tree，与D08原报告roots、packet、profile/snapshot/updates及覆盖对象绑定。原packet namespace保持`d08-fixed-demo/d03-v1_1`，C04私有profile显式映射到本次repo；该映射仅用于本轮受审固定数据。

## 来源、权限和验收边界

B04交接`05d7d015`、B05交接`78068bc6`、D08交接`31d691fc`已在默认分支。本轮复用D08现有实测激活，运行源码为`18051ca5d9d92ff7c1575f6db294951c025167d7`；其25份物理源码与对应Git对象逐一一致。D08镜像与manifest、B05工具锁和native绑定均记录于真实报告；B05镜像ID与既有受审证据相同。现有共享测试镜像保留，原激活文件未改写。

C04独立PostgreSQL账号沿用B02精确bootstrap，非superuser/createdb/createrole/replication；临时数据和密钥文件清理完成。Gitea仅使用一次性账号和专用只读PAT，未连接长期平台的数据或令牌。D08网络拒绝探针的目标在本轮私有激活副本中指向临时fixture，不作为长期服务或完整AC-ISO的复验。

所有对外结果`gate_eligible=false`。任务执行成功与安全判定分开；D08单能力完整不等于secret/SAST/SCA/恶意包整体完整，所以干净输入仍partial/unknown，命中为block。D05完整情报、C08最终ref许可、生产和任意上传不属于本轮交付，不列为C04技术阻塞。

## 失败与修复记录

[development-failures.json](development-failures.json)保留所有阶段。最初的服务内Headers迭代错误、Gitea tree嵌套解析错误及旧协议尝试继续保留；旧`protocol-before-native.json`与`workers-interim-64.json`为历史通过记录，当前唯一证据对为real-integration.json和real-workers.json。

本次复核另保留[套件重叠失败](review-workers-overlap.json)：64项和7作业均通过，但先前协议夹具正常退出导致原容器保留检查失败；串行重跑后整体PASS，检查条件未放宽。

本轮新增：Git文件名引用导致的setup失败（workers-setup-1.txt）；缺少docker0（attempt2）；内部网络不适用旧脚本的loopback端口路径（attempt3）；C03拒绝非测试SQLite（attempt4）；原始Git ref缺Gitea分支记录及容器标签冲突（attempt5/6）。已分别改用NUL分隔文件清单、任务专用网桥、真实最小权限PG、独立标签与Gitea分支API。标签冲突残留经精确归属核验回收；后续完整清理复验通过。

Git ref/API差异的最小真实复现见[诊断](fixed-ref-diagnosis.txt)与[修复验证](fixed-ref-api-verification.txt)；当时使用的临时诊断源码保存在experiments/*.py.txt，仅供审查。日志末尾空格的检查失败以独立正常提交修正，最终差异与暂存检查通过。未删除、跳过测试或放宽覆盖/安全阈值。
