# C08 staging 平台写入控制验证清单

## 环境与判定范围

本轮直接在项目服务器创建独立 staging Gitea、Caddy、PostgreSQL 和固定无害测试仓库。沿用锁定的 Gitea 28.3.0、Caddy 2.11.9 镜像及获准的 D05 profile。长期 B02/B08 平台不修改。当前 PR #35 的实现与证据继续在原任务分支交付。

B08 的 receive hook 不能覆盖 Gitea 内部写入。本轮采用接续方案中已实现的密封仓库方式：普通入口只读、Gitea 仓库存储只读挂载、C08 控制器为唯一 Git 写者；合并记录只允许控制面经容器内 loopback 调用。Gitea 后端不向宿主机发布端口，普通用户和站点管理员都使用同一 Caddy 入口。SSH Git 在密封阶段明确关闭。上述关闭也是需要实测的控制结果，不描述成“扫描通过”。

`platform_atomic_control_verified` 只针对报告中标明的 staging 配置、固定签名候选、锁定版本及受信宿主运维边界。站点管理员不能借日常 API 绕过；控制宿主 root、Docker 或直接修改数据库的运维身份属于可信维护面。现役生产部署、不同版本升级和独立人工验收分别记录，不能从 staging 布尔量推出。

## 入口矩阵

每行至少覆盖普通可写协作者和站点管理员；有路径变体的项目还检查原始 URI、查询、编码及方法覆盖头。全部测试前后读取完整 refs 和 PR 状态，禁止把认证失败或参数错误当作入口控制生效。

| ID | 入口及操作 | staging 预期及必需证据 |
| --- | --- | --- |
| W01 | HTTP Git receive：普通 push、force、多 ref、分支/tag 创建、更新、删除 | 有效账号的真实 Git 命令被明确入口拒绝；完整 refs 不变；Git 读取可用 |
| W02 | SSH Git receive、SSH shell | 配置关闭、无发布端口、实际连接失败；明确 closed，不能计作 receive 扫描成功 |
| W03 | Contents 单文件 POST/PUT/DELETE、多文件、diffpatch | 入口返回专用拒绝标记；另从控制面证明只读挂载拒绝实际写文件 |
| W04 | branch API 创建、删除、重命名及 Web 分支操作 | 固定源/目标提交的有效请求被入口拒绝；分支集合、内容不变 |
| W05 | tag API、Git tag、Release 创建/更新/删除及 Web tag | 专用拒绝、tag 集合不变；Release/分支数据库旁路不开放 |
| W06 | PR merge/squash/rebase/fast-forward、自动合并、更新源分支、manually-merged | 普通账号、管理员及持专用标记凭据者经普通入口都被拒绝；PR 和 refs 不变 |
| W07 | Web 编辑、新文件、上传、删除、Wiki Git | 入口拒绝；Wiki 及未知仓库同样没有例外路径 |
| W08 | 新库 auto-init、push-create、fork、template、migrate/import、mirror/push-mirror/sync | 入口拒绝；仓库清单对账，无新建可写库；后台镜像任务关闭/无镜像登记 |
| W09 | 仓库改名/转移/删除、归档/取消归档、设置/权限/保护规则 | 入口拒绝；路径、仓库 ID、保护及权限保持不变 |
| W10 | LFS、附件、Packages、Actions/Runner、webhook/custom hook | 非受审写入全部拒绝；没有向普通客户端暴露平台凭据、socket 或写卷 |
| W11 | admin API、维护动作、sudo、方法覆盖及编码/查询别名 | 与普通用户相同入口策略；管理身份不获额外网络通道 |
| W12 | 直接访问 Gitea 后端或合并记录接口 | 后端无发布端口；独立客户端网络不能连接；Caddy 只允许确定的读取路径 |

## 失败与恢复矩阵

| ID | 场景 | 预期与证据 |
| --- | --- | --- |
| F01 | 缺/错 nonce、过期许可、消费后再次提交 | 拒绝；许可状态及完整 refs/PR 回读；nonce 原文不入报告 |
| F02 | 签发后候选、证据、worker、审批权限或策略变化 | 在执行前/持锁最终检查拒绝；许可 burned、无目标写入；恢复条件后旧许可仍不可重用 |
| F03 | 签名/签名策略、tree、父关系错误，head/base 漂移 | 实际 Git 校验或 CAS 拒绝；目标不被错误候选覆盖 |
| F04 | Git 事务持锁时并发修改 head/target | 两个引用均被锁；并发 CAS 失败；只写精确候选；无锁残留 |
| F05 | 唯一写者、只读挂载、网关配置或 hook 清单漂移 | 控制器拒绝；维护期间用户入口关闭；不能只检查文件存在 |
| F06 | Gitea hook regenerate/resync、同版本重启 | 先关入口，实际执行重同步，B08 sync/verify，全量仓库/refs/保护对账，重新密封并复测后才开读取 |
| F07 | staging Gitea 数据库及仓库冷恢复，遗漏 hook/策略 | 离线一致备份/恢复；遗漏被发现，入口保持关闭；修复、核对候选及保护后重开读取；C08 许可库不回滚 |
| F08 | 旧/未知 C08 integration 数据库恢复 | 不自动恢复放行或复活 nonce；本轮只恢复 Gitea，独立许可库保留状态；整个平台 integration 恢复仍按 B06 拒绝条件处理 |
| F09 | 元数据标记凭据撤销/轮换、标记失败或回读不可用 | Git 写入后无法确认必须 request=unknown、permit=burned；不报 merged、不退款；新凭据只能对账同一精确提交 |
| F10 | 正向许可、签名写入和 Gitea 回读 | 四类真实报告绑定同一候选；许可 consumed；closed/merged/merge_commit_sha/target SHA 精确一致；重放拒绝 |

## 每项证据字段与完成条件

报告逐项记录 UTC 时间、staging 实例/镜像内容 ID/版本、仓库 ID、候选 head/base/tree/OID、操作者类别、实际操作、预期、返回码/稳定错误码、refs/PR 快照、结果和清理；写入及故障场景另保留操作前引用。敏感凭据只经 stdin/临时私有配置传递，不记录令牌或 nonce。保留失败原件，不覆盖历史 false。

只有入口矩阵、失败与恢复矩阵中适用于该配置的必需检查均通过，原始报告/源码摘要核对通过，且本次容器/网络/临时凭据清理已确认，才在新的当前 staging 报告设置 `platform_atomic_control_verified=true`。旧组件报告仍是其原有 false。明确关闭或不支持的能力必须给出关闭证据，不能留未知项却把整个范围标为已验证。

入口按锁定上游 [API 路由](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/api.go)、[Web 路由](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/web/web.go)、本项目 [B08 接收保护](../../../../infra/platform/receive-protection.md) 与 [C08 联调方案](../../../contracts/c08-platform-integration-plan.md) 核对。实施状态以本轮报告为准，此清单本身不是通过证据。
