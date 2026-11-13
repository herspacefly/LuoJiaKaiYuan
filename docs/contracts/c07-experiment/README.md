# C07 最小可行性实验协议

版本 `c07-experiment-draft.1`，本轮于 2026-11-13 接续单服务器受限实验。最小 CLI 的机器格式保持；另有精确摘要准入的固定服务器控制器，真实证据见[shared-demo](../../acceptance/evidence/T-C07/shared-demo/README.md)，当前采用边界见[能力结论](capability-decision.md)。不冻结 C01/C08 最终许可接口，不签发生产许可，不实现 B08/C08 控制器。C维护协议；平台与隔离由实际证据及非作者技术复核支撑，不冒签成员。

## 输入与机器格式

- [案例清单](cases.json)：继承 B01 的21类写入口，37个案例；包含HTTP/SSH首写及正常/拒绝对照、多ref、Web/API/merge/导入、重同步/升级、同名状态、管理员旁路、head/base/候选/old-ref竞态、过期重放及故障。入口别名不等于功能已启用。
- [manifest Schema](manifest.schema.json)、[未启用示例](manifest.example.json)：目标必须为专用HTTPS实例的 `c07-*` owner/repo、普通writer身份、明确对象和预算，默认confirmed=false，目标版本/身份及B04前置SHA未定，不会凭示例运行。API与HTTP远端绑定同origin，SSH远端同主机和固定repo。
- [观察 Schema](observation.schema.json)、[合成示例](observation.example.json)：kind区分protocol_double/real_integration；固定instance/repo/actor、版本、依赖SHA、case/run/fixture、整组before/after refs、更新批次及其摘要、退出码/HTTP状态/耗时/故障。没有原始Token、URL、上游私有响应或代码正文。
- [候选绑定合成向量](binding.example.json)：比较instance/repo/head/base/candidate_tree/expected_old/ref/policy/batch/nonce、到期点和已消费状态。`binding_mismatches`只比较输入，**不验签、不锁ref、不保存nonce、不证明原子性、不签授权**。真实签名/一次性消费/最终锁内校验留待目标扩展点实验及C08。

前置 SHA 按各任务 handoff.source_commit 精确匹配。当前 B04 已由 PR #18 完成新版固定无害演示，旧 PR #16 被替代；CLI 接受该确切 source、两位真实非作者复核及 review/授权记录摘要，也保留具备真实记录的旧 D 评审路径。缺失、篡改或 SHA 不符仍拒绝，不要求成员冒签已由专项授权结项的 B04。C01 基础设计、B02 受控平台和 D03 原生固定输入已交接；实际 C07 目标为专用 runtime 中的一次性副本，原平台写入口保持关闭。

服务器控制器是操作者维护实验，不是任意用户作业：外置 operator 所有的准入绑定精确代码、固定对象 pack、daemon、镜像和非作者审查文件摘要。B04 原 probe 的准入配置不修改；临时容器无网络/host mount/socket/公开端口，固定 loopback 请求由受信控制器驱动。读取有效限额和挂载条件后运行维护 hook，仓库自定义脚本仍禁止。
早期合成对象适配输入形状为 `{"version":"c07-oid-inventory.1","object_ids":["<固定OID>"]}`：旧形状继续用于协议替身。实际已支持合入的D03 `d03-fixtures-v1.1`原生expected-manifest：验证kind/object_format、固定commit类型/摘要、history-clean和history-removed语义。默认示例已钉其source SHA、清单SHA256及固定OID，不要求D改格式，也未修改D目录。D03的integration_ready=false表示下游扫描/平台尚未运行，不阻塞其已Done的固定输入交付；B02/B04真实门禁仍保留。

## 预算与拒绝协议

沿既有安全方案/B01上限：普通blob>104857600 bytes拒绝、接收展开预算536870912 bytes、对象50000、接收10000ms；本稿不因实验增加额度，manifest只能取相同或更严格值。允许样例、违规样例和混合batch分别验证；预算上限不是吞吐承诺。扫描故障/缺规则/超时/缺结果/覆盖缺口一律不能当作清洁。

探针的实际资源约束另作区分：每个Git子进程有墙钟时限（push最多10秒，快照5秒），stdout+stderr总量最多1MiB，超限/超时终止该进程组；源对象复制的存储字节和文件/目录数有界，不接收symlink/alternates，不继承source配置/refs/hooks。它不是扫描器，复制存储量不等于已验证接收端的展开字节/可达对象数或blob阈值。真正隔离/网络/CPU内存磁盘限额由B04提供，不能在平台主机补跑。

结果必须保留实际退出码/响应/整组ref，而非仅写PASS。拒绝时目标**全部正式refs**保持不变；任一部分更新标 `OBSERVED_BYPASS`。未知、超时后无法取到快照、身份/版本/对象不匹配均受阻，不用空map冒充未知结果。首写必须证明目标最初无refs，不能拿已有README库当首写。

## 最小自动探针与未自动化入口

实现入口为 [C07 probe](../../../services/integration/c07/README.md)，不依赖未合并C02或完整C03。

- `run`支持HTTP/SSH固定对象接收（前五个案例）及普通writer创建 `luojia/security=success` 的同名状态。Git源仅为固定D03对象，在全新临时bare库中验证，禁来源hooks、全局配置、URL重写、隐式代理及任意shell命令；不提供强推、删除ref、管理员或跨库操作。
- 多ref拒绝探针不请求客户端 `--atomic`，以确认平台不能只在客户端主动请求原子推送时才整组拒绝。并列一条允许和一条拒绝样例，逐项核对完整ref map。真正最终ref锁内CAS仍需目标仪表与竞态证据。
- 同名状态探针只证明实际API是否接受普通主体提交的context及其producer，**不会尝试合并或据此宣称门禁安全**。状态成功/refs未变均不足以验证可信来源；须接续同case的受控真实合并拒绝和最终ref证据。
- 通用 CLI 不自动覆盖 Web、其他 API、导入/存储、管理员或生命周期；固定服务器控制器另实测 API contents、重同步/重启、限定管理员 API、原生合并与竞态。原平台未开放的入口由维护边界实测拒绝。准确范围和 NOT_RUN 以 shared-demo/entry-inventory.json 为准，不从单一 Git refs 观察推断独立分发入口。

## 观察与最终结论分离

`OBSERVED_EXPECTED`仅表示输入观察符合预期；`INCONCLUSIVE`表示缺控制/receipt或仅有绿勾；`OBSERVED_BYPASS/OBSERVED_UNEXPECTED`表示引用变化不符合预期。receipt_sha256仅是**待人工核验的证据关联摘要，不是签名或可信来源证明**。包括receipt摘要的合成记录也不能解锁任何入口。

`coverage`始终输出 `BLOCKED / production_authorization=false`，逐入口 `NOT_PROVEN_KEEP_CLOSED`。它是证据差距报告，不是自动授权/完整验收器。关闭状态描述要求B采取的策略，不表示本工具已经修改平台。实际采用结论另由真实证据、非作者技术复核和当前用户授权支持；本轮只采用有证据的接收能力和对两个不可靠方案的 NO_GO，不因字段齐或替身通过变成完整 SUPPORTED，也不冒签 B/D/A 人类。

## 真实最小实验序列

1. B提供B02实例、真实Gitea/Git版本、受控临时库、全部开放入口及目标hook适配摘要；B04基础隔离真实通过并由D复核。D03给无害fixture固定OID、预期拒绝原因与来源摘要。C AI在明确SHA对齐manifest，测试数据冻结、正常操作与竞态扰动分开。
2. 在独立执行区验证本探针与版本/身份正控。新库先无refs，再分别测HTTP和SSH首写允许/拒绝；每例使用专用测试库或全新c07-run ref。记录目标实例/版本、实际身份和批次，拒绝需关联可信接收轨迹而非错误密码。
3. 对全部21入口分别运行允许/违规/禁用控制；Web/API/merge/import不能以HTTP receive结果代替。非Git入口还要检查目标内容/可见性及下载分发，单看主库refs不足。原生入口不可拦截则保持关闭/不可见隔离，不把事后webhook当接收前保护。
4. 普通writer提交同名成功，尝试受控PR合并，应被可信来源门禁拒绝；管理员从UI/API/底层ref尝试旁路，在专用测试实例操作，禁止以本协作GitHub仓库当实验对象。通用 CLI 不持管理凭据；固定操作者控制器仅实测缺 status 时的 admin force_merge API，其余管理员路径 NOT_RUN。
5. 固定candidate tree/head/base/old-ref/policy/batch/nonce，受控暂停到最终锁内校验前；另一测试主体分别移动head/base/ref，再释放、并发及重放。需要服务端锁/事务与ref更新事件关联，证明核验与更新同一原子边界；“先读一致再写”不算证明。无可靠正式扩展点就停止完整控制器，交方案比较。
6. B在测试平台完成hook重同步、重启/升级/空白恢复，再重跑首写、SC-04/06和来源/原子案例；hook缺失时目标不可写。C不暗改Gitea核心或自行覆盖必要hook。

依据为官方 [Git receive-pack](https://git-scm.com/docs/git-receive-pack)、[Git hooks](https://git-scm.com/docs/githooks)、[Gitea hooks配置](https://docs.gitea.com/administration/config-cheat-sheet/)。前两者只说明Git接收语义；不能据此推断Gitea所有内部写路径都经过同一钩子。版本候选详见[ADR](../../decisions/0001-platform-baseline.md)，本轮未新确认核心选型。
