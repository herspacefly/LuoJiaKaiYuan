# T-B03 执行记录

1. 目标：让核心仓库权限/协作真实可用，并保留可信来源与最终 ref 尚未完成的安全边界。
2. 基线：`610582fc3949e5a4057e86b550252185ee8ebbcb`；分支 `codex/T-B03-qwqwq397-core-collaboration`。
3. origin fetch/push 已核对为 `herspacefly/LuoJiaKaiYuan`，集成基线为 `ZhiXieYunShu(Zhang)`，不向 `MVP` 提交。
4. 开发前置 T-A05、联调/验收前置 T-B02 均按 handoff 的实际 source SHA 核对满足。
5. 顺序：策略/角色矩阵 → 静态与替身反例 → 一次性真实 Gitea → 文档/证据 → 独立评审。
6. 写入限 B 的 `infra/platform/`、本任务证据与交接；不修改 C/D 契约、远端保护或成员权限。
7. 风险：原生签名绿勾不证明可信生产者、候选绑定、反重放或最终 ref；全写入口保护也未实现。
8. 不执行上传代码；临时仓库只含工具生成的无害文本/模板，随机项目与凭据结束后精确清理。

## 输入与实现

- T-A05 来源 `c10fdd6c82f1a4cfe881101a7428730fd0aa5f4b`；T-B02 来源 `f73cc879755ca3f502771d3b188ecd710b6e4693`，其 Gitea 28.3.0、锁定镜像、启动方式和临时身份路径可用。
- 新增失败关闭的 `tb03-collaboration-v1` 策略、标准库真实探针和单元/协议替身。探针不复用主实例，在随机 Compose 项目和回环端口创建公私库、四个账号；匿名构成第五类角色。
- 真实 probe 只生成安全文本和平台模板，不运行仓库内容。Token 按角色最小 scope；TLS 校验证书、SSH 固定主机公钥；没有宿主 socket、特权、数据库宿主端口或管理密钥外发。
- 保护 `main` 禁止直推/强推，要求签名和一名非作者批准，阻止过期/拒绝/正式审查请求及管理员绕过；只允许 Squash。签名私钥为本次随机密钥，`0600` 暂存到任务专属卷，报告不含秘密。

## 检查与真实结果

- `python3 -m unittest infra/platform/test_collaboration.py`：20 项 PASS，覆盖策略变异、渲染、Token scope、拒绝分类和 profile 防逃逸。
- `python3 -m unittest discover -s infra/platform -p 'test_*.py' -v`：101 项 PASS。首次在 macOS 发现 `/var` 与 `/private/var` 指向同一路径却被 B02 挂载白名单误拒；改为白名单两侧都取规范路径后回归通过，没有扩大允许目录。
- `python3 infra/platform/verify_collaboration.py --check-policy`：PASS。
- `python3 infra/platform/verify_collaboration.py --report docs/acceptance/evidence/T-B03/collaboration.json`：真实 PASS；Engine 29.9.2/API 1.56，arm64 宿主模拟 `linux/amd64`，Gitea 28.3.0。
- 真实覆盖五角色 API/Git 权限、公私库、branch/tag/fork、组织团队、Issue/PR/模板、保护分支、直推/强推/越权反例、审查阻塞/批准、Squash 内容/父提交/服务端 SSH 签名及撤权回归。验证合并 SHA 见证据。
- 随机容器、网络、卷和凭据工作区清理 PASS。主实例、正式数据和远端 GitHub 配置未改。
- T-C08 的可信状态来源/候选绑定/最终 ref 和 T-C07/T-B08 的全写入口保护明确 `NOT_RUN`，未伪造 status context 或完整 AC-GATE/AC-PUSH。

## 交付状态

- `implementation_ready=true`、`integration_ready=true`：策略、可复跑工具和一次性真实集成证据可供 D02/B05/A06 接续。
- `acceptance_ready=false`、`status=in_review`：本任务要求的独立评审尚未完成；PR 用于审查，不由作者 AI 自批自合。
- 真实报告同时绑定 policy、探针、B02 `manage.py`、Compose、Gitea 配置和模板摘要；当前摘要已逐项复核一致。
- 被检查的实现与真实证据 source commit 为 `51353c0b1290e4ed78c209f8c685083050280120`；已正常推送任务分支并创建待评审 [PR #17](https://github.com/herspacefly/LuoJiaKaiYuan/pull/17)，目标为 `herspacefly/LuoJiaKaiYuan` 的 `ZhiXieYunShu(Zhang)`。后续交接记录提交只关联该 source/PR，不递归追逐自身 SHA；未自批自合。
