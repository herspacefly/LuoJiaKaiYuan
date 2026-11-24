# T-D09 安全组合回归

2026-11-24收尾：源码修复、实际检查、原件归档和接续材料已交付 [PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41)。同日完成非作者独立评审（负责人张宇翔授权的AI技术审查：审阅最终候选36bd6d6的代码改动、复测239项本地检查并核对真实原件），批准后合并（merge commit 7433960），任务分支已删除；人类领域签字未取得。按用户最新要求，本轮未启动或重跑门禁。

受测代码为 **24e95c40d953e7b233df902696e4ed74a2eb7cab**。其后仅证据/交接提交，全部infra/services/tests字节与该提交匹配。2026-11-24只读取回既有作业原件，没有重新执行作业。原三份交接见 [handoff.json](../../../planning/ai-handoffs/T-D09/handoff.json)，下一位先看 [CONTINUE.md](CONTINUE.md)。

## 实际结果

| 检查 | 结果和范围 | 原件 |
| --- | --- | --- |
| 本地D09 / C08 / C04 / C09与专项守卫 | 239项PASS，无跳过；D09-14/31是真实临时Git，其余作业/身份按用例明确为替身 | [命令/退出码/日志摘要](runs/24e95c4/local-invocation.json)、[逐文件来源](runs/24e95c4/checkpoint-check.json) |
| gate-confirmed | 158项PASS；四个独立原生CI/secret/SAST/SCA报告、真实Gitea/PostgreSQL、当前审批和精确候选；仅main ref从base移到候选，PR读回已合并，消耗许可不能重放 | [报告](runs/24e95c4/retrieved-20261124/current/gate-confirmed.json)、[调用](runs/24e95c4/retrieved-20261124/current/gate-confirmed.invocation.json) |
| gate-unknown | 156项PASS；未知或缺失必需检查在写入前拒绝，正式ref/PR保持原样，nonce烧毁，恢复条件后重放仍拒绝 | [报告](runs/24e95c4/retrieved-20261124/current/gate-unknown.json)、[调用](runs/24e95c4/retrieved-20261124/current/gate-unknown.invocation.json) |
| PostgreSQL组件 | 3项PASS、实际身份唯一性SQL查询48次；PostgreSQL17.11，integration非超级用户。身份/作业/报告为替身，组件不代替上面真实门禁 | [报告](runs/24e95c4/retrieved-20261124/current/postgres.json) |
| 真实举报/ACL | 136项PASS，临时OAuth/权限/限制/恢复；报告内容仍为合成，不冒称实际扫描 | [报告](runs/24e95c4/retrieved-20261124/current/moderation.json) |
| 原件与代码核对 | PASS；报告摘要、精确候选、四独立身份、ref/nonce、时序/私有干净副本、清理及源码逐文件一致；4种损坏证据均拒绝 | [检查器](runs/24e95c4/retrieved-20261124/verify.py)、[结果](runs/24e95c4/retrieved-20261124/verification.json) |
| 清理和平台原状 | 作业结束、执行池空；临时容器/网络已销毁，其他镜像ID保留，原三个平台容器healthy，运行时配置摘要不变 | [本次只读后查](runs/24e95c4/retrieved-20261124/current/postflight-20261124.json)、[作业后查](runs/24e95c4/retrieved-20261124/current/postflight.json) |
| 非作者独立评审 | APPROVED（2026-11-24）；负责人张宇翔授权的独立AI技术审查：代码审阅、239项本地复测与真实原件核对，PR #41 已合并（7433960）；人类领域签字未取得 | [PR #41 评审记录](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41) |

既有串行作业实际时间为2026-11-23 21:05:52–21:12:52（Asia/Shanghai）。两个独立0700、Git干净源码副本、各套件精确命令/退出码/报告摘要见 [execution.json](runs/24e95c4/retrieved-20261124/current/execution.json)。原件于11月24日取回，归档SHA256见 [transfer.json](runs/24e95c4/retrieved-20261124/transfer.json)。取回不改变执行时间或源码版本。

伪同名状态、workflow/规则修改、旧head/base、过期/撤销许可、证据移除、策略变化等拒绝分别记录实际HTTP/错误码及ref。unknown采用“未知/不完整检查在正式写入前拒绝”，与上游C08历史“写Git后元数据unknown”不同，不能用其旧summarize替换本轮判断。

## 最小修改与环境

D09-16原先复现四任务复用容器身份仍可签许可。控制修复为C08 native.py导入/使用时拒绝RUNTIME_IDENTITY_REUSED，test_native.py正控按任务独立身份。[授权](authorization.md)、[修复前复现](identity-reproduction.json)和历史补丁均保留。

真实回归另定位root umask077生成0600 ref、Gitea UID1000无法读取的夹具缺陷：verify_native_approval.py保留安全诊断，staging_control.py恢复临时ref后记录PR，verify_native_candidate.py为可信Git helper/FixtureWriter设置命令级core.sharedRepository=0644；普通私有控制文件仍0600，容器只读挂载、原拒绝判据及持久配置不变。新增3项真实Git权限/恢复守卫。没有公共接口、迁移、依赖锁或现役部署变更。

指定团队实例仍为i-bp1cgu6q2xx1uelxxn18；解释器复用按原C08哈希锁安装的root私有venv。官方情报仅刷新既有四公开坐标，不下载或执行恶意包；[原始provenance](runs/ce8e483/official/provenance.json)、[作业前登记摘要](runs/24e95c4/snapshot-pins.json)和离线检查核对其执行时有效性，不给旧快照续期。

原空间阻塞已解除：只释放CI专用ext4卷未用保留块，首次348606464 bytes可用，2GiB总配额和256MiB前置未降低，未预留数据库20GB，见 [容量原件](runs/20261123/capacity.json)。任务镜像和非缓存构建层仅按来源证明、空池/控制锁、image rm --no-prune回收；逐套件image/build-cleanup原件在current目录，其他镜像ID均保留。最新可用348585984 bytes，原平台不变。

## 历史与交付边界

Workbench空stdout和下载超时导致11月23日检查点无法取回结果；11月24日Workbench只读通道已恢复，完整原件已导出。SSH新主机密钥仍未核实，本轮未使用SSH、未改known_hosts或关闭校验。该备用入口问题不再阻塞本任务交付。

旧FAIL、NOT_RUN和PASS全部保留原SHA。ce8e483/f28171e的真实FAIL原件仍在各runs目录；af44b16同因FAIL的原件已补取到 [历史目录](runs/24e95c4/retrieved-20261124/history/af44b16/gate-confirmed.json)。9013813/622ebb1/5ee484c组件PASS和2eb1289的136项结果仅为历史，不代填本轮。旧check_delivery.py绑定更早db3c514/2eb1289材料，不作为此次原件核对入口。

本轮仅单服务器固定受审无害样例、合成临时角色和明确测试实例；不声明现役生产开放、任意上传代码或完整GitHub产品安全。implementation_ready=true、integration_ready=true、acceptance_ready=true（限本轮受限范围；独立评审为负责人授权的AI技术审查，人类领域签字未取得）；无需成员补代码。逐项验收与证据审计由 T-D07 继续。
