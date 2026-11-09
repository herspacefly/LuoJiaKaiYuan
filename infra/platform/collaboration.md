# T-B03 核心权限与协作验收 profile

本 profile 只用于一次性验收 Gitea 28.3.0 的核心仓库协作和权限。它从 T-B02 的锁定镜像与安全基线生成独立 Compose 项目，在随机回环 HTTPS/SSH 端口创建临时组织、公私仓库和账号；不会修改或复用 B02 主实例、正式卷、正式账号或凭据。探针只提交工具生成的无害文本和仓库模板，不运行仓库内容。

## 角色与允许范围

| 角色 | 公共仓库 | 私有仓库 | 组织与设置 |
| --- | --- | --- | --- |
| 匿名 | clone/read | 不可发现、不可 clone | 不可写 |
| 非成员 `b03-outsider` | clone/read、可建个人 fork | 不可发现、不可 clone | 不可写组织仓库 |
| 读者 `b03-reader` | read | clone/read、Issue 评论 | 不可 push/tag/改设置；撤出团队后立即失权 |
| 写者 `b03-writer` | read/write | 分支、tag、Issue、PR | 不可直推/强推 `main`，不可改仓库设置 |
| 管理者 `b03-admin` | 管理 | 管理、独立评审与合并 | 仍受保护分支约束，不能管理者绕过合并门禁 |

测试组织固定为公开的 `b03-collaboration`，以便匿名公共 clone 形成真实正例；私有仓库仍保持私有。读、写、管理三支团队使用明确的 `read`、`write`、`admin` 权限，不依赖组织所有者的隐式授权。

## 平台设置

策略源为 [collaboration-policy.json](collaboration-policy.json)，检查脚本对下列安全项采取精确、失败关闭的校验：

- `main` 禁止直接 push 和 force push；合并要求 1 个非作者批准、已签名提交，并阻止过期批准、拒绝意见、未处理正式审查请求和管理员绕过。
- 仅允许 Squash 合并；验证生成的合并提交只有一个父提交，tree/内容与 PR head 相同，并含可由平台公开签名密钥验证的服务端 SSH 签名。
- 不配置虚假的 status context。Gitea 原生签名验证只证明本次提交签名，不证明可信检查来源、候选绑定、反重放或最终 ref 授权。
- Actions、Packages、Webhook、custom hooks、迁移与镜像入口保持关闭；PostgreSQL 不发布端口，无宿主 Docker socket、特权容器或宿主目录便利挂载。
- HTTPS 与 SSH 只发布到随机 `127.0.0.1` 端口；HTTPS 使用本次私有 CA 并校验证书，SSH 固定本次 `known_hosts`，不关闭主机密钥检查。
- 平台签名私钥仅进入任务专属 Gitea 卷，权限为 `0600`；报告只保留公开密钥一致性、主机指纹和结果，不保留账号密码、Token 或私钥。

## 运行

从仓库根目录执行。静态策略与 20 项单元/协议替身不启动容器：

```bash
python3 infra/platform/verify_collaboration.py --check-policy
python3 -m unittest infra/platform/test_collaboration.py
```

真实探针会启动一次性 Docker 项目，要求 Docker Engine、Compose、`git` 与 `ssh-keygen` 可用。不要并发运行两个 T-B03 探针；脚本独占 `/private/tmp/collaboration-probe-tb03`，发现已有目录或符号链接就拒绝继续：

```bash
python3 infra/platform/verify_collaboration.py \
  --report docs/acceptance/evidence/T-B03/collaboration.json
```

脚本在开始前检查锁定镜像、`linux/amd64` 容器平台、最小权限、任务专属卷/网络/secret、回环端口和关闭入口。运行中创建四个临时账号，匿名为第五类角色；每个 Token 仅取得该角色所需 scope。成功或失败都会尝试删除本次随机项目的容器、网络、卷和凭据目录；清理不完整会使命令非零退出，不能将旧报告当作新结果。

## 证据与边界

本轮真实结果记录在 [T-B03 collaboration.json](../../docs/acceptance/evidence/T-B03/collaboration.json)，包含 Engine/Gitea 版本、逐项 PASS/NOT_RUN、输入摘要、验证过的 Squash SHA 和清理结果。实际宿主为 arm64，锁定的 `linux/amd64` 容器以模拟方式运行；该结果是本机一次性集成证据，不是生产或跨机容量结论。

下列内容故意没有配置成假绿灯：

- T-C08 的可信状态生产者、候选 SHA 绑定、反重放和最终 ref 原子授权；
- T-C07/T-B08 对 Web/API/import/mirror/new-repo 等全部写入口的统一接收保护；
- 生产域名、跨机可达性、扫描/CI 隔离、备份恢复和完整产品验收。

后续任务应读取本次策略和证据，但必须在自己的最终 ref/接收门禁上重跑正反例；不能用 Gitea 的原生 `verified` 标记替代确定性安全门禁。
