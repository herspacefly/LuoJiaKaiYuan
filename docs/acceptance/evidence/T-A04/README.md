# T-A04：两平台模板和远程配置准备

日期/时区：2026-11-01，Asia/Shanghai。操作者：A 角色 AI（协助 herspacefly）；B/D 领域评审：pending；负责人已明确确认 W1 文档完成，见 [确认记录](user-confirmation.md)。本轮仅 W1 文档/设计，验收对应 AC-DOC 的模板分项，不签署整个 AC-DOC/AC-CORE。handoff 中 acceptance_ready=true 仅指本次负责人确认的 W1 文档交付范围，integration_ready 仍为 false。

## 产物和证据边界

| 产物 | 用途与状态 |
| --- | --- |
| 两平台三类 Issue 与 PR 模板 | 四组配对；Issue 五项元数据相同，labels/assignees 均为空；正文保留任务、分层就绪、真实检查和评审字段 |
| [remote-facts.json](remote-facts.json) | 本次 GitHub 只读结果：权限、分支、标签、里程碑和套餐错误；不含凭据 |
| [remote-plan.example.json](remote-plan.example.json) / [Schema](remote-plan.schema.json) | T-A04/v1-draft 配置设计输入；applied=false，禁止当作平台 API 请求或已生效配置 |
| [github.CODEOWNERS.draft](github.CODEOWNERS.draft) | 只用已核验 write/admin 的真实账号；放证据目录，不自动启用 |
| [check_templates.py](check_templates.py) | 本任务离线静态入口，使用已有 PyYAML/jsonschema；不装依赖，不连服务 |
| `static-report.json` | 本次实际执行的结构检查、反例与输入 SHA256；不代替平台解析或人工评审 |
| [交接](../../../planning/ai-handoffs/T-A04/handoff.json) | 被验证源码 SHA、分支/PR、三层就绪与未完成项；任务保持未验收 |

开发基线为 `25b61e301216247a266a348c721c4437605d94e9`；受检文件如仍在工作区，以报告输入摘要及最终 source_commit 为准。无前序未合并依赖，无应用/Compose/运行锁文件；后续新增不按旧快照回退。

## 已核验的远程事实

对象：`herspacefly/LuoJiaKaiYuan`，private，默认分支 `ZhiXieYunShu(Zhang)`；origin fetch/push 均为该仓库的 SSH 地址。连接器与 gh 认证均返回 herspacefly。权限 API：A admin、B/C/D write；只证明当前 API 授权，不证明 B/C/D 已各自完成 clone/push/PR 演练。

本次执行 `git status --short --branch`、`git log -1 --oneline`、`git ls-files`、`git remote -v`、`git branch -vv`、`git fetch origin`、`git ls-remote --symref origin HEAD`；四人权限使用 GitHub 连接器 `get_repo_collaborator_permission`。连接器未提供标签/里程碑/规则集列表入口，使用 `gh api` 只读补查；精确参数与退出码保存在 remote-facts.json。分支/标签/里程碑查询退出 0；规则集退出 1、HTTP 403，返回升级 Pro 或公开仓库的提示。403 是能力限制证据，不能推断所有规则细节，更不能记保护通过。当前两个分支 protected=false。

GitHub 现有标签：accessibility、bug、documentation、duplicate、enhancement、good first issue、help wanted、invalid、question、wontfix；里程碑返回空数组。未创建 Issue、标签或里程碑，未改套餐/保护/权限/可见性/默认分支。Gitea URL、精确版本、默认分支、账号与标签清单均未知，真实 UI、权限及保护测试 NOT_RUN。

## 标签、里程碑和账号映射草案

JSON 示例中标签两平台用同名：复用 bug/enhancement/documentation；待授权补 type:task、priority:P0/P1、status:blocked/in-review。标签只是检索辅助，任务正文的分层状态及证据才是判据；未规划的既有标签保留，不删除或重命名。Issue 元数据不预填这些待同步项，未来同步后须成对修改并再验 UI。

M1–M5 对应 milestones.md 的 2026-10-29–11-27，日期均为 Asia/Shanghai 日历日期；不是重新承诺交付，也不会自动将状态改 Done。远端创建时先按标题匹配，记录每个平台独立返回的编号和 URL；到期时间须明确换算时区。任务关联保留 T-ID，未创建远端对象前不填猜测编号。

GitHub 登录名按 team 已确认绑定，Gitea 字段为 null。B 提供具体实例后，各成员在安全渠道完成登录和权限核对，A 回填真实登录名及证据，再按各平台真实 API/界面准备操作，不要求把 Token 发到聊天或提交入库。Schema 限定本轮未应用草案；未来确认 Gitea 字段、真实配置或新增版本时需更新并评审 Schema，不能直接把 false 改 true 当验收。

## CODEOWNERS 的分别适用条件

GitHub 草案覆盖 A 默认资料、B 平台、C 集成、D 扫描/质量与模板/工作流/规则文件，依据 team；scripts 未来按具体脚本领域再细化。`/.gitea/` 的 owner 仍是 GitHub 用户，因为它描述的是 GitHub 仓库内的该目录。GitHub 按最后匹配规则取 owner，同一行多人是任一满足；领域+安全同时评审由 team 和后续受控规则落实。CODEOWNERS 不会改变写权限。

后续 GitHub 目标路径为 `.github/CODEOWNERS`，需先核对私有库套餐支持及非作者评审；本轮未复制到生效目录。Gitea 1.25 对照文档使用 Go 正则，搜索顺序为根、docs、.gitea，不能复用 glob。Gitea 账号未知，因此本轮**不生成含用户规则的 Gitea CODEOWNERS**。路径设计为 `.gitea/CODEOWNERS`；待确认账号后以角色映射生成 `^infra/`、`^services/integration/`、`^services/(ai|scanner)/`、`^tests/` 等规则，在具体 Gitea 版本验证转义、匹配和重叠语义；不得用 GitHub 用户或占位用户替代真实身份。

格式依据：[GitHub CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)、[Gitea 1.25 Code Owners](https://docs.gitea.com/1.25/usage/repository/code-owners/)。本地 glob 小样例仅核对草案路由，不声称实现任一平台完整解析器。

## 静态验证及故意失败反例

在仓库根目录运行：

```bash
python3 docs/acceptance/evidence/T-A04/check_templates.py --self-test --report docs/acceptance/evidence/T-A04/static-report.json
git diff --check
git diff --cached --check
```

检查器实际结果见 static-report.json，工具版本随报告记录。只读取本项目文档和合成数据，不运行仓库上传代码、应用、模型、扫描器或 CI。检查四组逐字配对、六份 YAML 元数据（包括重复键拒绝）、字段/标题类型、空标签/指派人、配置 Schema 与手册日期、真实 GitHub owner、交接 Schema、本任务本地文件链接；输入摘要支持复核，链接检查不等于浏览器渲染/外链实时可用。

可信内存反例包括：缺 about、重复键、错误标题类型、未知标签/指派人、配对漂移、冒称已应用、误用 main、未确认 Gitea 账号、重复角色、错误颜色、里程碑日期颠倒、虚构检查生产者、未知 CODEOWNER。预期全部被拒；不修改仓库文件，不发真实越权请求。它们只证明文档检查器拒绝错误输入，不证明平台 ACL 或合并拒绝。

提交前另外人工核对文件范围、暂存差异及敏感信息；没有运行真实 secret/SAST/SCA，不能称扫描通过。无依赖安装、服务启动、数据迁移或清理真实对象。

## 后续真实 UI / 保护验证（本轮 NOT_RUN）

1. B 核对实际平台版本、默认分支和模板搜索优先级；D/非作者评审本轮 source_commit，记录决定，作者不代签。GitHub 必须先经授权合并者将本 PR 合入当前默认分支；Gitea 还需明确目标仓库并集成相应文件。两端分别记录 SHA，不将 GitHub 合入当 Gitea 同步。
2. 在新建 Issue 选择页逐一打开 Bug/Feature/Task，检查名称、说明、标题前缀及正文；标签和指派人应为空。新建 PR 比较页检查本轮正文与分层字段；不提交预览即可先检内容。URL 预填参数可能覆盖模板，使用无覆盖参数的新页面。保存脱敏截图、角色、步骤和版本；本 PR 通过 API 提交正文不是模板 UI 测试。
3. A/B 评审 workflow 保护草案。GitHub 当前套餐限制不自动解除；全 PR 保护与纯文档直推授权的冲突需负责人明确。不伪造必需 context，不改成绿勾；Gitea 使用其独立安全方案和可信证据控制器。
4. 另有明确远程管理及隔离测试库授权后，验证有权者正常流程成功、只读/无权写入失败、缺审批/失败/缺失/同名伪状态不得合并，并记录候选 SHA 与错误响应。不得在当前协作库故意强推、删除或破坏保护。配置不支持时记录 BLOCKED，不能只截图 Merge 按钮当成功。

本次检查发现 backlog.md 仍有姓名/账号和权限未核实的旧表述，和 team 及本次 API 结果不一致；未直接修改白名单外文件，提供 [可应用补丁](backlog-account-facts.patch)。后续 A 核对当时基线后运行 `git apply --unidiff-zero --check docs/acceptance/evidence/T-A04/backlog-account-facts.patch`，确认再单独同步，不夹带其他任务状态。

负责人于 2026-11-01 明确要求本任务标 Done，按 W1 文档设计与本地静态交付范围结项；不改变 UI/保护动态测试、成员演练为 NOT_RUN、B/D 领域评审为 pending 的事实。远程验证由后续平台任务完成，PR 是否合入单独记录。配置回退是撤销本任务模板改动的后续评审提交，无数据库迁移，无服务重启。
