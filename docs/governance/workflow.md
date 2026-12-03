# 分支、PR 与任务工作流

## 仓库、集成基线与授权

唯一协作远端为 [herspacefly/LuoJiaKaiYuan](https://github.com/herspacefly/LuoJiaKaiYuan)。GitHub 默认分支及 `git ls-remote --symref origin HEAD` 均指向 `main`。当前集成基线采用 `main`；`MVP` 保存历史 MVP 实现，不是默认分支且不接收当前开发提交。每位成员在独立工作副本中工作，并核对 `origin` 的 fetch/push 地址与该仓库一致。

2026-11-01 负责人明确授权：四名成员在各自电脑副本协作；AI 可自主创建任务分支、本地提交、向上述仓库推送自己的任务分支，并创建或更新本任务 PR，无需重复索取同范围授权。纯文档修改（包括本次工作准则和成员信息同步）检查通过后自动提交并正常推送现场核实的默认分支，无需再次确认；代码、配置、依赖、数据库、CI、权限/安全策略及重要架构或验收标准变更，即使只修改 Markdown，也走独立任务分支与 PR。混合改动按 PR 处理，不将他人提交或未合并功能夹带到默认分支。推送不等于业务验收；适用检查须通过。负责人于 2026-12-03 授权 AI 自主复核、合并自己负责的 PR，并上线自己负责的课程平台变更。此授权不替代平台强制检查，也不扩大到分支保护、可见性、成员权限或其他任务的修改。

2026-11-28 用户进一步授权项目常规服务器操作：已明确任务范围内可自主备份、部署、验证及按需重启服务，异常时回滚，边界见 [AGENTS.md 第 4–5 节](../../AGENTS.md)。不随意改变真实用户数据或权限；重大影响、安全配置、不可逆迁移和付费事项仍先确认。该服务器授权不自动撤销某次任务的“不提交/不推送”等明确限制，也不扩大 Git 管理和 PR 合并权限。

仓库名称与旧 Windows 目录同名，不代表应读取或恢复旧项目源码。当前工作副本、用户指定的远端和本项目规则才是协作对象。

| 分支 | 用途 | 规则 |
| --- | --- | --- |
| `main` | 当前公共集成基线 | 纯文档检查后自动提交并正常 push；其他改动经评审 PR 合入 |
| `MVP` | 历史 MVP 实现 | 只作历史参照；不是默认分支，不接收当前开发提交，不覆盖或合并历史 |
| `codex/<task-id>-<member>-<topic>` | AI 实现的任务分支 | 每任务一个主责；成员标识避免撞名；只推自己拥有的分支 |
| `docs/`、`feat/`、`fix/` 等任务前缀 | 人工或其他工具任务分支 | 同样按任务、成员和主题唯一命名，不复用别人的分支 |
| `release/`、版本标签 | 将来发布 | 不由普通任务推送授权自动创建 |

## 每个人的电脑与 Git 同步

每人独立 clone 和工作目录，不共用同一工作目录轮流切分支。AI 先检查 Git 状态、当前分支、origin 的 fetch/push 地址、认证账号和待推提交；认证由现有安全工具管理，不要求成员把 Token 发到聊天。origin 必须归一化为上述 GitHub 仓库，HTTPS 与 SSH 都可；不自动重写不匹配远端。

在工作区干净且已核对对象后，AI 可 fetch（不 prune），从最新集成基线创建唯一任务分支。已有任务分支继续工作，不为“整洁”重建；已有未合并任务成果以明确分支/PR/SHA 共享，不能把“能 fetch 到”当作“已经验收”。默认以已合入基线的成果联调；确需使用未合并前序 PR 时，先核对双方约定及接口版本，记录依赖 PR 与 SHA，保持 Draft，不作为验收通过依据。

集成基线变化时只更新自己的任务分支：优先 merge 基线并正常推送，避免为 rebase 已公开历史而要求强推。冲突先判断归属，只解决本任务范围内可确定的冲突；涉及他人未合并改动或接口取舍，先形成具体方案，不覆盖或丢弃。更新后重新运行受影响检查。

## 提交、推送与 PR 的执行顺序

1. 核对目标仓库、当前任务、分支归属、修改范围和待推的全部提交。已有本地未推提交若不是本任务所需依赖，不混入任务 PR；必要前序提交要在 PR 写明。
2. 完成当前已解锁部分的实现、服务内测试、配置与操作说明。缺真实环境仍完成可独立部分，区分 `implementation_ready`、`integration_ready`、`acceptance_ready`，见[执行矩阵](../planning/task-execution.md)。
3. 选择本任务文件暂存，检查暂存差异、敏感信息和 `git diff --cached --check`。使用 Conventional Commits，不用 `git add .` 混入他人文件，不把删测试/跳过/假成功当修复。
4. 本地提交后再次核对完整推送范围：纯文档按上述授权正常推默认分支，其余检查通过后正常推本任务分支。联调未解锁的实现可作为 Draft 分享；已知失败、未运行项与原因必须写清，不能转为可合并状态。
5. 走任务分支的改动创建或更新本任务 PR，显式指定目标仓库和基线 `main`，附上任务 ID、依赖 PR/SHA、分层状态、实际验证及交接记录。只补充本任务说明，不冒用其他人批准。
6. 已有远程同名分支先检查归属与历史；非快进拒绝说明远端有新提交，先 fetch、检查差异、合并自己的合法进展再验证。禁止 `--force`、`--force-with-lease`、mirror/all/tags 推送、删除远程分支、绕过 hook/保护或“重置再推”。
7. 适用检查实际通过后，由被授权合并者处理 PR。AI 可按负责人授权合并并发布自己负责的 PR，记录真实验证与回退点。认证/网络不足时保留本地成果和精确受阻项，不重复要求已经给出的推送授权。

纯文档直推前先 fetch（不 prune），确认远端默认分支和全部待推提交；仅在本地基于最新远端且只含已检查文档改动时，执行正常快进 push，例如 `git push origin HEAD:refs/heads/"main"`。如当前在含未合并实现的任务分支，应从最新默认分支隔离整理纯文档提交；非快进拒绝时重新 fetch、保留并兼容远端更新后复验，不强推；保护或权限拒绝时改走 PR 并如实报告，不绕过。任务分支的 push 目标格式是 `git push -u origin HEAD:refs/heads/<本任务分支>`，分支名由 AI 在现场确定并检查，尖括号不是可原样执行参数。本次实际推送与 PR 状态另在交付中记录，不把本文示意当已执行命令。

## PR 准入与独立评审

一个 PR 交付一个可说明结果；复杂任务可先交契约、再交本地实现与测试、最后补真实联调证据，不拆成无法判断的碎片。每个阶段均可推任务分支，只有验收前置与当前检查满足后才宣称任务完成。

其他 PR 至少一名非作者评审。涉及权限、隔离和存储时，按适用政策执行领域评审，目录所有者按[分工](team.md)参与。默认 Squash；当前仓库允许的合并方式并不等于团队已批准全部使用。新提交或合并候选变化后，受影响检查和审批适用性重新确认。

AI 可以代成员实现和运行检查、整理评审材料，但不能冒签人的决定。无需成员手写代码；评审发现的问题由对应任务 AI 修复。跨模块修复按预先记录的具体文件/接口/维护者/评审者执行，授权内不要逐文件反复询问；没有记录时先交复现与可应用补丁，见[交接模板](../planning/ai-prompts/handoff-template.md)。

Draft PR 也可能受私有仓库套餐限制。若 API 明确拒绝 Draft，可创建标题带 `[WIP]` 的普通 PR，并在开头写“仅供开发交接，禁止合并”、列出未满足项；记录实际 PR 模式，不声称平台已阻止合并。这是透明的流程降级，不是安全验收降级；不为开启 Draft 自动改套餐或公开仓库。见 GitHub [PR 创建接口](https://docs.github.com/en/rest/pulls/pulls#create-a-pull-request)。

## GitHub 保护能力的历史记录：流程约束与硬门禁分开

2026-11-01 GitHub 元数据返回：仓库为 private；默认分支是 `ZhiXieYunShu(Zhang)`；分支列表对当时默认分支和现为 `MVP` 的历史分支均返回 `protected=false`。规则集查询返回 403，并提示升级 GitHub Pro 或公开仓库才可用该能力。该结果不能被写成“保护已开启”，也不能推断成员账号都已有写权限。本次没有修改远程保护、套餐、可见性或成员权限。

上述按改动类型分流、禁止强推与 PR 规则目前是团队和 AI 必须遵守的流程要求，不能替代服务端强制保护。若需要服务器强制拦截，A/B 需核对当前套餐与权限并准备配置；涉及付费、改可见性或权限须明确授权，不为解决限制自动公开仓库或购买服务。GitHub 官方[分支保护说明](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)说明了私有库保护的套餐条件；[共享仓库与 PR 模式](https://docs.github.com/en/pull-requests/reference/pull-requests#collaborative-development-models)说明了任务分支与评审协作。

团队 GitHub 协作库的当前保护能力，与待建设平台的 Gitea 安全验收是两件事；不能因为 GitHub 有 PR 就宣称 Gitea 接收、扫描或可信合并已实现。

## 项目平台的未来必需检查

对将来建设的 Gitea 平台，仍按[安全方案](../security/code-security-plan.md)验证 `luojia/security`、`luojia/ci` 的可信来源、精确候选与策略；同名状态、缺失、失败、跳过、超时、覆盖缺口、情报过期均不得放行。普通仓库作者不能通过修改 workflow 伪造平台证据。接收/最终 ref 扩展点不可靠则不开放对应入口。

D04/C04 已有受限演示的真实结果链，PR #35 另有精确候选的原生检查与门禁证据；这些不等于现役平台部署或 GitHub 分支保护已接入可信生产者。不能为了显示绿色而配置虚拟成功。GitHub 的远程规则不会自动同步为 Gitea 配置，需分别实测。

## Issue、模板与状态

本地任务 ID 是当前任务真源，远程 Issue/标签/里程碑尚未因本次授权自动批量创建。需要创建时再明确操作范围；普通任务分支 push/PR 已获授权，无需重复问。

GitHub/Gitea 的三类 Issue 与一份 PR 模板成对维护。W1 使用 Markdown 预填模板：`name/about/title/labels/assignees` 五个元数据字段成对一致；PR 使用纯 Markdown。元数据中的 labels/assignees 暂为空数组，避免引用尚未同步到两平台的标签或账号。Markdown 不强制必填，也不是权限或合并门禁。平台格式依据分别见 [GitHub Issue 配置](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/configuring-issue-templates-for-your-repository)及 [Gitea 1.25 模板文档](https://docs.gitea.com/1.25/usage/issues-prs/issue-pull-request-templates/)；1.25 仅用于草案对照，不是选型冻结。

两平台分别使用 `.github/ISSUE_TEMPLATE/*.md`、`.github/PULL_REQUEST_TEMPLATE.md` 与 `.gitea/ISSUE_TEMPLATE/*.md`、`.gitea/PULL_REQUEST_TEMPLATE.md`。必须合入各自目标仓库的实际默认分支，再验证新 Issue/PR 的预填表现；把 `.gitea/` 推到 GitHub 不会使自托管 Gitea 同步生效。本协作库的默认分支仍是 `main`，不填 `MVP`。GitHub PR 的默认分支条件见[官方说明](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository)。不添加固定 ref 字段或平台专有表单字段，以免两平台误指分支。

本轮的[配置示例与 Schema](../acceptance/evidence/T-A04/README.md)准备同名标签、M1–M5 日期与账号映射；它们不是 API 请求，也没有执行器。保留已有标签，按名称核对后补缺，不重复批量创建、不把本地 T-ID 当远端编号；只有明确获准后才落远程管理配置。GitHub 当前已有 bug/enhancement/documentation 等标签、无里程碑；Gitea 清单未知。四人的 GitHub 权限 API 已返回 A admin、B/C/D write，详见 [team 账号字段](team.md#已确认账号字段t-a042026-11-01)与[本次只读证据](../acceptance/evidence/T-A04/remote-facts.json)，不等于各成员推送演练通过。

CODEOWNERS 本轮仅在证据目录保存 GitHub 草案；Gitea 登录名和仓库权限未知，禁止直接照抄 GitHub 账号。后续核对套餐、权限和领域评审后，GitHub 使用 `.github/CODEOWNERS` 的 glob；Gitea 使用 `.gitea/CODEOWNERS` 的 Go 正则，并排查根目录和 docs 中更高优先级文件。GitHub 同一行多个 owner 只要求任一 owner 批准，不能表达领域和安全必须各一人；仍按 team 执行人工评审。[GitHub CODEOWNERS 文档](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)与 [Gitea 1.25 文档](https://docs.gitea.com/1.25/usage/repository/code-owners/)分别约束两种格式，静态检查不冒充平台解析验收。

### T-A04 保护草案与后续验证

| 对象 | 待评审配置方案 | 生效条件 / 当前状态 |
| --- | --- | --- |
| GitHub 协作库默认分支 | PR 评审至少 1 位非作者、陈旧审批失效、讨论解决、禁止强推/删除、管理员遵守规则；纯文档直推授权与全 PR 保护的冲突必须由负责人明确后再配置 | 当前 protected=false，规则集查询 403；不自动购买套餐、公开仓库或改保护 |
| GitHub 必需状态 | 只选真实可信生产者的检查，本轮不配置虚构 context | 尚无 CI/扫描生产者；不能复制未来 Gitea context 当已运行检查 |
| 自托管 Gitea | 按安全方案设计禁止普通直推/强推/删除、非作者审批及关键双领域评审、可信签名和 Squash；必需 luojia/security、luojia/ci 还要来源/候选绑定及最终 ref 拒绝控制 | 待 B 提供实例/精确版本，C/D 完成能力实验和门禁；原生配置不能代替可信结果台账 |

静态复核命令：`python3 docs/acceptance/evidence/T-A04/check_templates.py --self-test`（使用环境已有 PyYAML/jsonschema，不安装依赖）及 `git diff --check`。它检查四组配对、元数据、Schema、账号/日期映射、草案所有者和本任务相对链接，合成反例只验证检查器拒绝行为。实际日志见 [T-A04 证据](../acceptance/evidence/T-A04/README.md)。

合入后由 B 核对路径、D 核对内容并保存默认分支 SHA、服务版本、浏览器步骤和脱敏截图：新建 Issue 选择页应列出 Bug/Feature/Task，逐一检查标题与正文；新建 PR 检查正文；不提交测试工单即可先看预填。含旧模板的页面不能作为本轮成功证据。若后续明确授权在隔离测试库执行保护验收，再用写入者/只读者验证缺审批、失败/缺失/伪造状态和无权修改被拒，符合条件的候选由独立合并者验证成功。本轮 UI/保护动态测试均为 NOT_RUN，不向当前真实库故意发起强推、删除或绕过操作。

状态区分本地实现、任务分支已推送、Draft/待评审 PR、已合并、真实联调、最终验收。`Done` 要有任务规定的前置、证据与评审，不能只看提交、推送或 PR 合并。没有无用分支/工作区的清理授权时保留现场，不自动删除分支或 worktree。
