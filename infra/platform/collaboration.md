# T-B03 核心权限与协作验收 profile

本 profile 只用于一次性验收 Gitea 28.3.0 的核心仓库协作和权限。它从 T-B02 的锁定镜像与安全基线生成独立 Compose 项目，在随机回环 HTTPS/SSH 端口创建临时组织、公私仓库和账号；不会修改或复用 B02 主实例、正式卷、正式账号或凭据。探针只提交工具生成的无害文本和仓库模板，不运行仓库内容。

## 角色与允许范围

| 角色 | 公共仓库 | 私有仓库 | 组织与设置 |
| --- | --- | --- | --- |
| 匿名 | clone/read | 不可发现、不可 clone | 不可写 |
| 非成员 `b03-outsider` | clone/read、可建个人 fork | 不可发现、不可 clone | 不可写组织仓库 |
| 读者 `b03-reader` | read | clone/read、Issue 评论 | 不可 push/tag/改设置；撤出团队后立即失权 |
| 写者 `b03-writer` | read/write | 分支、tag、Issue、PR | 不可直推/强推 `main`，不可改仓库设置 |
| 仓库管理者 `b03-admin` | 管理已分配仓库 | 管理、评审与合并 | 非站点管理员、非组织所有者；不能读未分配私有库，撤出管理员团队后失权 |

测试组织固定为公开的 `b03-collaboration`，以便匿名公共 clone 形成真实正例；私有仓库仍保持私有。单独的 `b03-bootstrap` 仅负责初始化、组织所有权与团队成员设置，不属于五类被测身份。管理员团队使用仓库级 `permission=admin`；读写团队使用 Code/Issues/PR 单元权限。Gitea 28 在传入非空 `units/units_map` 时会切换为单元权限，不能用它代替仓库管理员权限。

Gitea 28.3.0 在移除管理员团队成员后会删除其仓库访问记录，重新加入成员并不自动重建该管理员记录。临时探针使用组织所有者的正式 API 将该团队权限降为 `read` 再恢复为原有 `admin`，触发权限重算；随后要求实际 `permissions.admin=true` 才继续。这是有记录的恢复步骤，不能宣称仅重新加入团队即可恢复管理权；不修改数据库或上游源码。未分配私有库的拒绝与管理员团队撤权反例均在恢复前实际验证。

## 平台设置

策略源为 [collaboration-policy.json](collaboration-policy.json)，检查脚本对下列安全项采取精确、失败关闭的校验：

- `main` 禁止直接 push 和 force push；合并要求 1 个非作者批准、已签名提交，并阻止过期批准、拒绝意见、未处理正式审查请求和管理员绕过。
- 仅允许 Squash 合并；验证生成的合并提交只有一个父提交，tree/内容与 PR head 相同，并含可由平台公开签名密钥验证的服务端 SSH 签名。
- 不配置虚假的 status context。Gitea 原生签名验证只证明本次提交签名，不证明可信检查来源、候选绑定、反重放或最终 ref 授权。
- Actions、Packages、Webhook、custom hooks、迁移与镜像入口保持关闭；PostgreSQL 不发布端口，无宿主 Docker socket、特权容器或宿主目录便利挂载。
- HTTPS 与 SSH 只发布到随机 `127.0.0.1` 端口；HTTPS 使用本次私有 CA 并校验证书，SSH 固定本次 `known_hosts`，不关闭主机密钥检查。
- 平台签名私钥仅进入任务专属 Gitea 卷，权限为 `0600`；报告只保留公开密钥一致性、主机指纹和结果，不保留账号密码、Token 或私钥。
- 强推反例使用写者密钥签名、没有父提交的独立提交；先确认它对 `main` 为非快进，再强推并确认远端 SHA 不变。它与正常直推分别验证。
- 读者实际浏览目录、渲染后的 README、两次提交历史和新增文件 diff；blame 的第 1 行必须指向已知提交，内容及提交作者与本地 Git 一致。
- Linux 上无敏感信息的临时 Caddyfile 为 `0644`，使丢弃全部 capabilities 的容器能读取；外围目录为 `0700`，含数据库密码的 app.ini 与凭据仍为 `0600`。

## 运行

从仓库根目录执行。静态策略和本地回归不启动容器；签名历史改写测试仅在临时仓库生成无害文本与一次性密钥：

```bash
python3 infra/platform/verify_collaboration.py --check-policy
python3 -m unittest infra/platform/test_collaboration.py
```

真实探针会启动一次性 Docker 项目，要求 Docker Engine、Compose、`git` 与 `ssh-keygen` 可用。不要并发运行两个 T-B03 探针；macOS 使用 `/private/tmp/collaboration-probe-tb03`，Linux 使用系统临时目录下同名目录，发现已有目录或符号链接就拒绝继续并保留原目录：

```bash
python3 infra/platform/verify_collaboration.py \
  --report docs/acceptance/evidence/T-B03/collaboration.json
```

脚本在开始前检查锁定镜像、`linux/amd64` 容器平台、最小权限、任务专属卷/网络/secret、回环端口和关闭入口。运行中创建五个账号，其中一个仅作初始化；四个被测账号加匿名构成五类身份。只有初始化 Token 使用 `all`，仓库管理员仍使用列明的最小 scope。

在检查 Engine、策略和工作区之前，脚本先原子写入本次 `FAIL` 报告；正常结束后再写最终结果。初始化失败、网络异常、已有工作区或运行中断均不能保留旧的成功结果。成功或失败都会清理本次创建的随机容器、网络、卷和凭据目录；清理失败返回非零并保留工作区供精确恢复，不删除预先存在的目录。运行中报告仍为 `FAIL`，只有完整验证及清理结束才可使用 `PASS`。

## 证据与边界

本轮真实结果记录在 [T-B03 collaboration.json](../../docs/acceptance/evidence/T-B03/collaboration.json)，包含 Engine/Gitea 版本、实际架构与是否模拟、逐项 PASS/NOT_RUN、输入摘要、验证过的 Squash SHA 和清理结果。该结果是本机一次性集成证据，不是生产或跨机容量结论。

下列内容故意没有配置成假绿灯：

- T-C08 的可信状态生产者、候选 SHA 绑定、反重放和最终 ref 原子授权；
- T-C07/T-B08 对 Web/API/import/mirror/new-repo 等全部写入口的统一接收保护；
- 生产域名、跨机可达性、扫描/CI 隔离、备份恢复和完整产品验收。

后续任务应读取本次策略和证据，但必须在自己的最终 ref/接收门禁上重跑正反例；不能用 Gitea 的原生 `verified` 标记替代确定性安全门禁。
