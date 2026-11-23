# T-D09 安全组合回归

2026-11-23检查点：继续原分支及 [Draft PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41)，未Done、未验收通过。**其他agent先读 [CONTINUE.md](CONTINUE.md)，不要重复启动已有远端执行器。** 原三份交接入口为 [handoff.json](../../../planning/ai-handoffs/T-D09/handoff.json)。

受测源码 **24e95c40d953e7b233df902696e4ed74a2eb7cab** 已merge公共基线65146a0（含已合并C06）并正常推送。检查点提交只追加证据/交接；[逐文件核对](runs/24e95c4/checkpoint-check.json)绑定实际受测代码。用户c.md/d.md改动保留且未纳入任务。

| 检查 | 当前事实 | 证据 |
| --- | --- | --- |
| D09组合回归 | 32项PASS；70条拒绝/HTTP/ref观察，D09-14/31为真实临时Git，其余身份/作业明确为替身 | [报告](runs/24e95c4/local.json) |
| C08 / C04 / C09 | 71 / 75 / 49项服务内PASS | [实际命令/退出码/日志摘要](runs/24e95c4/local-invocation.json) |
| 专项守卫 | PG4、unknown2+3、ref权限/恢复3，共12项PASS | [PG](runs/24e95c4/postgres-guards.txt)、[unknown](runs/24e95c4/unknown-guards.txt)、[语义](runs/24e95c4/unknown-semantics.txt)、[ref](runs/24e95c4/staging-ref-guards.txt) |
| 本地合计及来源 | 239项PASS、无跳过；受测代码/配置与记录提交逐文件一致，不是实际门禁批准 | [检查点](runs/24e95c4/checkpoint-check.json) |
| 官方情报 | 11月23日真实刷新原四公开坐标，固定摘要、原始响应及过期拒绝复核；旧时间不续期 | [provenance](runs/ce8e483/official/provenance.json)、[预登记](runs/24e95c4/snapshot-pins.json) |
| 空间 | 原不足256MiB已解除；只释放专用卷未用保留块，首次348606464 bytes可用，2GiB配额及256MiB线不变 | [容量原件](runs/20261123/capacity.json) |
| 两套真实门禁、当前PG组件和ACL | 已向指定实例提交24e95c4有界串行执行器，PID回执2912058；最终原件未取回，不能判PASS或代填NOT_RUN | [执行器](runs/24e95c4/launch.py)、[通道异常](runs/24e95c4/remote-observability.json) |
| 最终SHA非作者评审 | PENDING；最终技术证据未齐，尚未发最终候选评审请求，无实际批准 | [PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41) |

Workbench连续返回空stdout，随后导出超时；只读SSH备用被主机密钥变更校验拒绝。没有修改known_hosts或关闭校验。B先恢复可信控制通道，再由接续AI读取已有作业状态、导出原件并修复剩余问题。不要把传输退出码0当业务PASS。

## 源码与修复

原D09-16发现四个任务复用同一容器身份仍可签许可；最小控制修复在 `services/integration/c08/c08/native.py` 导入和使用时拒绝复用，`test_native.py`正控使用独立身份。[授权](authorization.md)、[修复前](identity-reproduction.json)与历史补丁保留。无数据库迁移、公共接口或现役部署变更。

本轮还修复真实测试夹具：`verify_native_approval.py`保留白名单诊断；`staging_control.py`先恢复临时ref再读PR，保留原拒绝判据及拒绝时ref；`verify_native_candidate.py`为可信Git helper及FixtureWriter加入命令级 `core.sharedRepository=0644`，避免root私有umask产生UID1000不可读的0600 ref，不写持久配置、不改变只读挂载。新增真实Git守卫验证ref0644、普通私有文件仍0600。修复后真实结果尚待取回，不宣称缺陷已通过完整验收。

D09 unknown检查未知/不完整结果在正式ref写入前拒绝，nonce烧毁后不可重放；不能沿用上游C08历史“Git已写后元数据unknown”的summarize。具体实现、命令及接续步骤见CONTINUE。

## 清理与历史

239项本地精确命令在调用记录；远端精确命令、环境、超时和清理逻辑在执行器。旧 `check_delivery.py` 的db3c514/2eb1289检查不作为当前完整验收。清理仅处理activation/manifest/本次非缓存构建日志证明的自己镜像和构建层，空池及控制锁下 `image rm --no-prune`，保留其他全部镜像ID，不force或prune共享缓存。脚本见 [镜像](runs/20261123/cleanup_owned_images.py)和 [构建层](runs/20261123/cleanup_owned_builds.py)。13:03:55 UTC观察到清理后348585984 bytes；完整清理原件仍在服务器，未伪造本地摘要。当前执行器已经逐门禁集成清理，不要在其运行时另行清理。

| 历史源码 | 实际记录及限制 |
| --- | --- |
| db3c514 / 2eb1289 | 本地32项 / 真实举报ACL136项；原门禁NOT_RUN，原件和real目录保留 |
| 2fe2c11 / 50e682f | PG就绪FAIL、查询0次、cleanup PASS，初始化脚本权限问题 |
| 9013813 / 622ebb1 / 5ee484c | PG组件3项、实际唯一性查询48次PASS；身份/作业/报告/合并适配仍替身，门禁NOT_RUN |
| ce8e483 | 四原生报告入账、154项拒绝检查执行，最终审批FAIL，资源清理确认；[原件](runs/ce8e483/gate-confirmed.json) |
| f28171e | 同因FAIL，全部STALE_CANDIDATE；[原件](runs/f28171e/gate-confirmed.json)、[日志](runs/f28171e/gate-confirmed-failure.txt)；独立Gitea诊断重启自身失败，不记全程PASS |
| af44b16 | 先恢复ref再记录仍FAIL；后确认为umask权限。服务器原件打包后下载超时，未取回原始摘要 |
| 24e95c4 | 本地239项PASS；真实执行器已提交，最终状态未取回，保持BLOCKED |

历史失败、NOT_RUN和旧PASS均按原SHA保留。当前 implementation_ready=true、integration_ready=false、acceptance_ready=false。本轮仅固定受审无害样例和临时角色，无恶意代码、逃逸、第三方目标或破坏性压力；不声明生产/任意上传代码安全。
