# T-D09 接续入口（2026-11-23 检查点）

继续 **PR #41 / codex/T-D09-JJLR7-security-bypass**，不要另开PR，不标Done、不转Ready、不自批自合。受测代码SHA为 `24e95c40d953e7b233df902696e4ed74a2eb7cab`；后续检查点提交仅含证据/交接。当前源码逐文件核对及239项本地结果见 [检查点](runs/24e95c4/checkpoint-check.json)。先读三份 [交接](../../../planning/ai-handoffs/T-D09/handoff.json)。

## 先恢复可观测性，禁止重复启动

指定实例仍为 `i-bp1cgu6q2xx1uelxxn18`。已提交有界串行执行器：

- 脚本：`/tmp/luojia-d09-gates-24e95c4.py`，提交时PID `2912058`。
- 状态及报告目录：`/tmp/luojia-d09-real-24e95c4/`。
- 顺序：gate-confirmed → gate-unknown → postgres → moderation；每步上限1500秒，前一步FAIL即停止后续。
- 两套门禁各用新建的独立root私有、Git干净副本；每步前检查无其他验证器、执行池空，门禁保留256MiB线。
- 执行器原件：[launch.py](runs/24e95c4/launch.py)。最终状态**未取回**，不能推断已通过，也不能把提交回执当实际门禁执行或NOT_RUN证明。

Workbench连续三次返回退出码0但stdout为空，包括 `date -u`；报告导出随后超时。必要的只读SSH备用也被主机密钥变更校验拒绝，未删known_hosts、未关闭严格检查。[异常记录](runs/24e95c4/remote-observability.json)保留请求号及未经核实的新指纹。由B先通过可信ECS/Workbench控制台核对实例身份和控制通道；不要直接信任报错中的指纹，也不要反复盲跑命令。

通道恢复后，先只读获取状态；没有完整stdout不能记成功：

```bash
workbench exec -i i-bp1cgu6q2xx1uelxxn18 -c 'cat /tmp/luojia-d09-real-24e95c4/execution.json' --timeout 30
workbench exec -i i-bp1cgu6q2xx1uelxxn18 -c 'docker -H unix:///run/luojia-b04/docker.sock ps -aq' --timeout 30
```

核对该PID/子进程是否仍在执行、状态文件时间、既有原三个平台容器是否healthy，**先等待已有任务结束，不得并发另启门禁**。不要为释放端口或接续而杀身份不明的进程。执行器可能已完成，是否完成以原件为准。

## 随后接什么

1. 下载该目录的execution/preflight/postflight、四套件报告和invocation、各次镜像/构建层cleanup JSON。目录内 `*.private.txt` 可能含私有内容，不批量公开；仅在私下定位错误后脱敏归档。核对每份报告的真实源码SHA、退出码、摘要、实际检查和清理；原件写入新的证据目录，不覆盖本检查点。
2. confirmed必须四个原生报告、真实PG/非超级用户、精确ref写入及PR读回、伪状态/workflow/规则/旧候选拒绝全部通过；unknown必须未知/不完整结果在ref写入前拒绝，nonce烧毁、恢复状态后重放仍拒绝、ref/PR不变。D09 unknown语义不同于上游C08历史“Git已写入后元数据unknown”；不要调用旧summarize冒充该语义。
3. PostgreSQL组件当前SHA还需取回3项/实际唯一性查询次数；moderation当前SHA也需取回。9013813/622ebb1/5ee484c的PG组件PASS、2eb1289的136项真实ACL是历史，不能补当前结果。
4. 若有新缺陷，由D09 AI按授权最小修复B/C相关文件、保留失败、补回归、提交并重跑受影响套件。新代码提交后使用最新SHA；若只追加证据文档，先核对所有受测代码/配置字节仍匹配24e95c4，不能自称测试过后来的未运行源码。
5. 官方情报使用 [登记摘要](runs/24e95c4/snapshot-pins.json)，原始官方数据见 [provenance](runs/ce8e483/official/provenance.json)。不要改源时间；48小时快照边界和C08更短的时效仍执行。过期后按 [刷新脚本](runs/20261123/refresh_official.py)重新查询既有四个获准公开坐标，另存新目录/摘要并在作业前登记。无需下载或运行样例恶意包。
6. 技术结果完整后正常推同一分支，更新PR描述，再实际请求非作者C / PYbCu评审最终候选SHA（含C08身份修复、夹具修复、D09、真实原件与限制）。本检查点尚未发最终评审请求，无实际决定；不冒签批准。

## 已解决的空间问题与清理边界

系统盘约21GB可用与CI专用2GiB卷不同。按用户本轮授权，只把精确ext4卷未用root保留块26214改为0；首次可用从241233920升为348606464 bytes，门槛仍268435456、总配额仍2GiB、现役平台配置不变，见 [原件](runs/20261123/capacity.json)。没有“数据库须预留20GB”的新要求。

多轮测试的自己构建层会占空间。只按私有activation、manifest摘要和本次非缓存build步骤证明来源，空池/控制锁下 `image rm --no-prune`；不使用force、不prune共享缓存、不删除共享镜像/他人数据。脚本见 [镜像](runs/20261123/cleanup_owned_images.py)及 [构建层](runs/20261123/cleanup_owned_builds.py)。执行器已经集成每步清理，**不要在它运行时重复清理**。13:03:55 UTC实测清理后348585984 bytes，其他镜像ID集合保留；原件在服务器 `/tmp/luojia-d09-owned-builds-before-next.json`，尚待恢复通道后导出。

不要清除供接续用的原锁venv `/tmp/luojia-d09-2eb1289/.venv`、24e95c4控制目录、新私有源码副本或源bundle，直至原件导出/摘要核对、任务无人使用且清理对象明确。

## 三次门禁失败与修复线索

- ce8e483：四个原生报告已入账，154项拒绝检查执行，最终审批绑定FAIL；[原件](runs/ce8e483/gate-confirmed.json)。
- f28171e：只增加安全诊断，拒绝原因全部为STALE_CANDIDATE，审批身份匹配；[失败日志](runs/f28171e/gate-confirmed-failure.txt)。独立Gitea诊断显示临时ref恢复后API仍退回refs/pull/1/head；诊断重启阶段自身失败，不能称全流程PASS。
- af44b16：先恢复ref再记录PR，239项中的前一版238项本地通过，但真实门禁仍同因FAIL；该失败不能省略。服务器原件已打包 `/tmp/luojia-d09-af44b16-reports.tar.gz`（当时20379 bytes），下载超时，摘要未取回；[观察记录](runs/24e95c4/remote-observability.json)明确这一限制。
- 24e95c4：确定是root操作者umask077使重建ref为0600、UID1000不可读。仅在可信Git命令加入 `core.sharedRepository=0644`（非持久配置），覆盖临时ref和最终FixtureWriter；新增测试检查ref0644、普通私有文件仍0600。加上先恢复再记录，3项守卫PASS；真实重跑已提交，结果待取回。

本地用户c.md/d.md既有改动均保留、未提交；保留的安全备份在 `.local/d09-protected-prompts-20261123.patch` 和原stash，未经核对不apply/drop。另一个 `.local/worktrees/pr37-r2` 是别人的工作区，不操作。
