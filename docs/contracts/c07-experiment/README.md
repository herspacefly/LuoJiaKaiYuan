# C07 最小可行性实验协议

版本 `c07-experiment-draft.1`，2026-11-08。仅供 C07 受控实验与静态/协议替身验证；不冻结 C01 worker/最终合并接口，不签发许可，不实现生产接收控制器。C维护本目录；B负责目标平台与可信hook生命周期，D审隔离/固定对象和证据。未给出真实版本/资源前，扩展点全部NOT_RUN，不能依据下述设计宣称原生支持。

## 输入与机器格式

- [案例清单](cases.json)：继承 B01 的21类写入口，37个案例；包含HTTP/SSH首写及正常/拒绝对照、多ref、Web/API/merge/导入、重同步/升级、同名状态、管理员旁路、head/base/候选/old-ref竞态、过期重放及故障。入口别名不等于功能已启用。
- [manifest Schema](manifest.schema.json)、[未启用示例](manifest.example.json)：目标必须为专用HTTPS实例的 `c07-*` owner/repo、普通writer身份、明确对象和预算，默认confirmed=false，目标版本/身份及B04前置SHA未定，不会凭示例运行。API与HTTP远端绑定同origin，SSH远端同主机和固定repo。
- [观察 Schema](observation.schema.json)、[合成示例](observation.example.json)：kind区分protocol_double/real_integration；固定instance/repo/actor、版本、依赖SHA、case/run/fixture、整组before/after refs、更新批次及其摘要、退出码/HTTP状态/耗时/故障。没有原始Token、URL、上游私有响应或代码正文。
- [候选绑定合成向量](binding.example.json)：比较instance/repo/head/base/candidate_tree/expected_old/ref/policy/batch/nonce、到期点和已消费状态。`binding_mismatches`只比较输入，**不验签、不锁ref、不保存nonce、不证明原子性、不签授权**。真实签名/一次性消费/最终锁内校验留待目标扩展点实验及C08。

前置SHA按各任务handoff.source_commit精确匹配。B04须有基础真实隔离PASS及D（JJLR7）在该SHA的approved记录；证据文件必须存在。C01仅需已接收基础设计，D03需提供实际固定对象清单及就绪交接。2026-11-09复核：D03已合并并Done；B02 PR #15已合并并完成受控本机范围，但主实例仓库写入/SSH仍关闭，不能用只读身份接口代替C07写入实验；B04主线交接仍404，但已发现Draft PR #16（head 1b4a39a），其本地实现已交，真实节点/隔离验证及D复核均未运行；未把该未合并交接导入当前基线，本目录未预建其交接、伪造账号或假绿勾。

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
- Web、对象/文件API、导入/镜像、Wiki、LFS/附件/Release/Packages、管理员旁路、受控合并竞态与hook生命周期：已逐项设计，当前缺目标入口/配置和授权仪表，实际全部NOT_RUN；通用ref观察不证明非Git分发入口未发布。需B提供受控配置后由C AI补该目标适配并执行，未提供时不声称自动覆盖。

## 观察与最终结论分离

`OBSERVED_EXPECTED`仅表示输入观察符合预期；`INCONCLUSIVE`表示缺控制/receipt或仅有绿勾；`OBSERVED_BYPASS/OBSERVED_UNEXPECTED`表示引用变化不符合预期。receipt_sha256仅是**待人工核验的证据关联摘要，不是签名或可信来源证明**。包括receipt摘要的合成记录也不能解锁任何入口。

`coverage`始终输出 `BLOCKED / production_authorization=false`，逐入口 `NOT_PROVEN_KEEP_CLOSED`。它是证据差距报告，不是自动授权/完整验收器。关闭状态描述要求B采取的策略，不表示本工具已经修改平台。最终可行性结论须目标逐入口正反例、可信生命周期/事务证据、B/D非作者评审及A采用决定；不因全部字段齐或替身通过自动变SUPPORTED。

## 真实最小实验序列

1. B提供B02实例、真实Gitea/Git版本、受控临时库、全部开放入口及目标hook适配摘要；B04基础隔离真实通过并由D复核。D03给无害fixture固定OID、预期拒绝原因与来源摘要。C AI在明确SHA对齐manifest，测试数据冻结、正常操作与竞态扰动分开。
2. 在独立执行区验证本探针与版本/身份正控。新库先无refs，再分别测HTTP和SSH首写允许/拒绝；每例使用专用测试库或全新c07-run ref。记录目标实例/版本、实际身份和批次，拒绝需关联可信接收轨迹而非错误密码。
3. 对全部21入口分别运行允许/违规/禁用控制；Web/API/merge/import不能以HTTP receive结果代替。非Git入口还要检查目标内容/可见性及下载分发，单看主库refs不足。原生入口不可拦截则保持关闭/不可见隔离，不把事后webhook当接收前保护。
4. 普通writer提交同名成功，尝试受控PR合并，应被可信来源门禁拒绝；管理员从UI/API/底层ref尝试旁路，在专用测试实例操作，禁止以本协作GitHub仓库当实验对象。当前探针不持管理凭据、不执行这些管理员动作。
5. 固定candidate tree/head/base/old-ref/policy/batch/nonce，受控暂停到最终锁内校验前；另一测试主体分别移动head/base/ref，再释放、并发及重放。需要服务端锁/事务与ref更新事件关联，证明核验与更新同一原子边界；“先读一致再写”不算证明。无可靠正式扩展点就停止完整控制器，交方案比较。
6. B在测试平台完成hook重同步、重启/升级/空白恢复，再重跑首写、SC-04/06和来源/原子案例；hook缺失时目标不可写。C不暗改Gitea核心或自行覆盖必要hook。

依据为官方 [Git receive-pack](https://git-scm.com/docs/git-receive-pack)、[Git hooks](https://git-scm.com/docs/githooks)、[Gitea hooks配置](https://docs.gitea.com/administration/config-cheat-sheet/)。前两者只说明Git接收语义；不能据此推断Gitea所有内部写路径都经过同一钩子。版本候选详见[ADR](../../decisions/0001-platform-baseline.md)，本轮未新确认核心选型。
