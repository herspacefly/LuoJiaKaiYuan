# 四人分工与目录所有权

负责人于 2026-11-01 确认分工：**A 张宇翔（herspacefly）、B 周子哲（qwqwq397）、C 林钰桐（PYbCu）、D 汪梦琪（JJLR7）**。姓名与 GitHub 账号已绑定；2026-11-01 T-A04 权限 API 核对 A 为 admin、B/C/D 为 write；各成员独立副本的访问及推送仍需本人实测确认。本周四人均只做文档、规范、调研、计划和验收设计，后续周任务另按里程碑进入实施。

## 已确认账号字段（T-A04，2026-11-01）

| 角色 | GitHub 登录名 | GitHub 仓库权限 API 结果 | Gitea 登录名 / 仓库权限 |
| --- | --- | --- | --- |
| A | `herspacefly` | admin | 未提供 / NOT_RUN |
| B | `qwqwq397` | write | 未提供 / NOT_RUN |
| C | `PYbCu` | write | 未提供 / NOT_RUN |
| D | `JJLR7` | write | 未提供 / NOT_RUN |

对象为 `herspacefly/LuoJiaKaiYuan`；证据见 [T-A04 远端只读记录](../acceptance/evidence/T-A04/remote-facts.json)。API 权限不是本人推送实测，也不是 Gitea 身份映射；不填假账号。CODEOWNERS 在本轮仅提供[草案与启用条件](../acceptance/evidence/T-A04/README.md)，不宣称自动评审或保护已生效。

## 职责与第一天

| 角色 | 姓名/账号 | 主责与交付 | 第一项任务 | 主要交接 |
| --- | --- | --- | --- | --- |
| A 项目与验收 | 张宇翔 / `herspacefly` | 需求取舍、文档、任务、ADR 协调、验收结论；控制新增范围 | `T-A01` 审阅入口和任务，`T-A03` 收敛架构 | 给 B/C/D 冻结 P0 和决策；接收实测证据 |
| B 平台与部署 | 周子哲 / `qwqwq397` | Gitea/DB/代理、存储备份、平台运行、Runner 基础隔离 | `T-B01` 做版本/资源/端口/备份设计 | 给 C API/身份/URL，给 D 隔离执行资源 |
| C 业务集成 | 林钰桐 / `PYbCu` | 身份授权、事件、任务协调、扩展 API；需要时做最小扩展 UI | `T-C01` 评审身份/事件/任务契约 | 给 D 输入/输出/幂等协议；给 B 网络/密钥清单 |
| D AI/扫描与质量 | 汪梦琪 / `JJLR7` | 模型和扫描器适配、权限/隔离回归、报告与测试证据 | `T-D01` 做工具选择与验收样例设计 | 给 C worker 协议和错误；与 B 验证作业隔离 |

D 的工作以 P0 三类基础扫描、规则/情报和攻击回归优先，AI/自动依赖更新后置。B 主责接收/引用/执行隔离，C 主责可信结果/合并/举报入口，A 主责策略/例外/处置和范围；不把全部防攻击工作交给 D。W1 按新增任务人日重排，过载推迟 P1 或明确延期，不削减 P0 门禁/隔离/恢复。

## 目录所有权

| 路径/资料 | 主责 | 必需评审/协作 |
| --- | --- | --- |
| 根入口、规范文件、`docs/research/`、`docs/planning/`、`docs/plans/`、`docs/governance/` | A | 涉及领域的成员 |
| `.github/`、`.gitea/` 中 Issue/PR 模板 | A | D；平台路径由 B 核对 |
| `docs/architecture/repository-layout.md` | A | B/C/D |
| `infra/`、`docs/architecture/system.md`、`docs/onboarding/` | B | D 审隔离，C 审对接 |
| `scripts/` 中平台运维脚本（未来） | B | D；其他领域脚本由领域所有者评审 |
| `apps/`、`services/integration/`、`docs/contracts/` | C | D 审 worker，B 审 Gitea/部署 |
| `services/ai/`、`services/scanner/`、`tests/` | D | C 审契约，B 审执行隔离 |
| `docs/acceptance/` | D 维护证据；A 签署结论 | 实测者供证，A 不把自述当验收 |
| `docs/decisions/` | A 协调 | 改动所涉领域成员共同评审 |
| `docs/security/` | A 协调、D 维护规则/验收 | B 审接收/隔离，C 审可信结果/合并/处置；范围按负责人本次安全要求调整 |
| 各服务内部单元测试/说明 | 对应服务所有者 | D 审关键权限和失败用例 |
| `.github/workflows/`、`.gitea/workflows/`（未来） | B | D 必须审查执行权限；本次未创建 |

本次初始化由 A 的文档任务统一创建目录说明，不代表之后可绕过目录所有权改业务实现。账号已绑定，按本表路由人工评审；CODEOWNERS 尚需核对成员仓库权限并按 `T-A04` 单独配置和验证，不把姓名确认当作自动评审或强制保护已生效。

GitHub CODEOWNERS 用 glob；Gitea 1.25 用 Go 正则、搜索路径也不同，详见 [GH28/GT06](../research/sources.md)。`T-A04` 在账号和平台确定后，分别生成 `.github/CODEOWNERS` 与 `.gitea/CODEOWNERS` 并实测；不在根目录放一个假装同时兼容两平台的文件。

## 跨目录与评审规则

1. 任务明确列出路径和接口影响；对方所有者同意后才改其目录。同意记录放 Issue/PR，紧急情况由 A 协调。
2. 契约变化先由 C 组织评审，B/D 明确受影响配置/测试，再同步实现。未经确认不通过直接修改 Gitea SQL 或上游核心救急。
3. 每个 PR 至少一位非作者评审；涉及身份、执行隔离、持久化迁移，再加相应领域评审。没有空闲评审者时等待协调，不自批自合。
4. B/C/D 各自提供“实现+操作说明+可复现证据”，A 对照验收判定，而不是替其他人事后补测试。
5. 状态为 `Ready / In progress / In review / Blocked / Done`；Blocked 写具体依赖、可继续工作和解除条件，不用一句“等联调”代替。
6. 安全规则/忽略/必需工作流/权限/执行镜像修改必须有领域与安全评审；仓库作者不能自行关闭阻断事项或降低平台策略。有限例外和举报处置由 A 协调、D 复核，B/C 受控执行并保留审计。
7. 交接用[固定模板](../planning/ai-prompts/handoff-template.md)记录开发/联调/验收状态、SHA/PR 和证据。跨模块协作一次列清具体文件、维护者/实施者/评审者与真实授权记录；授权内由 AI 完成配套，无须成员手写代码，不允许伪造授权或覆盖并行改动。

## 日常节奏

每日用任务清单更新已完成、下一步和阻塞（建议十分钟）。每周用里程碑退出条件演示一次，保存脱敏证据；接口和目录争议由 A 当日收敛。每人同时进行一个主要任务，其他可审查工作作为等待期间的小任务。
