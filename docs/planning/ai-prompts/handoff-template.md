# 每项任务的统一交接记录

只在任务实际开始后，在 `docs/planning/ai-handoffs/<任务ID>/` 创建 `PROGRESS.md`、`BLOCKED.md` 与 `handoff.json`。不预建空任务，不在仓库根目录共用一份进度文件。AI 负责填写和更新，成员无需手写代码；测试证据仍放 `docs/acceptance/evidence/<任务ID>/`。

## 三份文件各做什么

- `PROGRESS.md`：不超过十行开工理解，之后记录输入/执行步骤/检查/下一步；引用对应接口、配置、测试及提交，不复制所有日志。
- `BLOCKED.md`：没有项写“无”；有项逐条写阻塞开发、联调还是验收，以及原因、可继续事项、解除人和操作。缺真实环境不能抹掉独立实现成果。
- `handoff.json`：供下一位成员或 AI 快速检查，结构遵循 [handoff.schema.json](handoff.schema.json)，字段见下表。双模式任务仍使用该结构，记录方式见下节；JSON 格式正确不等于真实前置通过，来源、权限、证据和评审仍须核验。

## 双分支任务怎样分别记录

只对实际涉及双模式的任务，在本任务目录下按需创建 `demo/`、`kvm/`，各放同格式的 `PROGRESS.md`、`BLOCKED.md`、`handoff.json`；不预建空记录、不引入新任务 ID 或额外 JSON 字段。根目录三份文件保留为下一任务的汇总入口。模式记录中的 task_id 仍为原任务 ID，branch/source_commit 填对应实际分支与被检查 SHA；尚无分支或 SHA 时在阻塞项说明，不能填约定名称假装已创建。

每种模式分别列目标环境、配置/镜像/工作流摘要、输入仓库/精确提交、准入材料、命令、执行结果、清理结果、评审和限制；证据按需存于 `docs/acceptance/evidence/<任务ID>/demo/`、`kvm/`。在现有 checks.command_or_step、artifacts.purpose/version 和 next 中说明模式；缺真实 KVM 的检查用 NOT_RUN/null 退出码，并在 blockers 说明学校环境解除步骤，不能用替身测试或 demo 结果填 PASS。

根 handoff 的 artifacts 引用已存在的模式记录；dependencies.record_path 指向实际使用的模式记录，不能只凭 task_id 把 demo 等同正式前置。根 readiness/status 以原任务正式验收范围汇总，demo 已验证但 kvm 必需实测/复核未满足时，acceptance_ready=false，不标 done；demo 的分项通过和下一步单独写明。模式内 acceptance_ready=true 只表示其明示范围的检查与评审齐备，不能继承为正式 AC-ISO/AC-CI、M3/P0 或发布通过。非双模式任务维持原三文件方式。

## 固定字段

| 字段 | 必填内容 |
| --- | --- |
| task_id / stage | 如 T-C02；阶段 W1/W2/W3/W4/M5/P1，按当前任务事实填写 |
| branch / base_commit / source_commit | 任务分支、开发基线 SHA、本轮被检查的代码 SHA；只有准备状态时 SHA 可为 null；不要为了把记录包含自身而无限生成新提交 |
| pr_url / pr_mode / status | 本任务 PR URL 或 null；pr_mode 为 none/draft/wip/review，区分真实 Draft 与 [WIP] 普通 PR；status 为 planned、in_progress、draft、in_review、blocked、done，不以 push 代替 done |
| artifacts | 相对于仓库根的真实代码/配置/Schema/测试/文档路径、用途、版本标识；未来文件留在 blockers，不放入已有产物 |
| dependencies | 每项前置 task_id、用于 develop/integrate/accept 哪一层、实际 source_commit、交接路径和是否满足；AND/OR 按执行矩阵，不机械要求两个可选项都通过 |
| readiness | implementation_ready：已交可供开发使用的本地成果；integration_ready：本任务真实接口/环境可供联调；acceptance_ready：最终前置、必需实测及独立评审齐备；三个 bool 分别记录，前一个不能自动推出后一个 |
| checks | 每项文档/单元/协议替身/真实集成/部署/人工类型、精确命令或操作、退出码、PASS/FAIL/BLOCKED/NOT_RUN、证据路径；只给脱敏输出 |
| reviews | 评审者/角色、被评审 SHA、记录 URL/路径及 pending/approved/changes_requested；未取得记录不写 approved，作者 AI 不冒签 |
| blockers | develop/integrate/accept/remote 层级、对象原因、owner、解除步骤及仍可做事项；不是笼统“等联调” |
| collaboration | 跨模块具体文件、修改理由/接口影响、维护者、实施角色、评审者和已有授权记录；无项用空数组 |
| next | 下一角色拿什么、从哪一步继续，以及需要的环境/配置位置；不放凭据内容 |

来源 SHA 指被验证的代码，不必等于包含 handoff 的提交 SHA；最终记录提交、PR 最新 head 和必要复验结果在 PROGRESS/PR 说明中关联。模板/示例的 planned、null 不代表任何任务已经开始或通过。

## 初始 JSON 示例（示意，不是实际任务证据）

```json
{
  "task_id": "T-C02",
  "stage": "W2",
  "branch": "codex/T-C02-member-api",
  "base_commit": null,
  "source_commit": null,
  "pr_url": null,
  "pr_mode": "none",
  "status": "planned",
  "artifacts": [],
  "dependencies": [],
  "readiness": {
    "implementation_ready": false,
    "integration_ready": false,
    "acceptance_ready": false
  },
  "checks": [],
  "reviews": [],
  "blockers": [],
  "collaboration": [],
  "next": ["核对 C01 契约与三类前置，再实施 API 客户端和本地测试"]
}
```

## 交接通过怎样判

开发接收方核对产物真实存在、输入 SHA/接口版本一致、适用本地检查通过；可以继续写代码，不等于可以运行真实扫描/作业。联调接收方再核对实例、网络、版本、资源和相应身份；正式扫描/CI 必须有 B04 独立执行区基础隔离与所需复核。demo 只按 [README 的限定范围](README.md#本次确认的双分支-ci-方案)，在 B04 demo 基础探针及 D 复核通过后运行受审固定样例，不能将模式记录当作正式验收。最终验收方按任务原判据和 [执行矩阵](../task-execution.md)核对前序真实结果及独立评审，不接受假状态/过期证据。

未合并 Draft PR 的代码可按双方约定的 SHA 用于开发准备；不能将该分支结果直接记为已集成验收。若依赖更新 SHA/Schema/规则，应重跑受影响检查并更新接收状态。

## 跨模块修复：预先一次说清，不逐文件重复审批

在 collaboration 写明具体文件/接口/维护者/实施者/评审者及同意记录。授权内的任务 AI 完成相关实现、配套测试和文档；无需成员补代码。缺授权时先交复现、可应用补丁和影响说明，维护者的 AI 接手修复，提出方回归。不能让两个 AI 同时覆盖共享 Schema、锁文件、策略或公共任务表。

任务分支/PR 推送已授权；修改别人的目录、远端保护/权限等不会因写了 collaboration 而自动获权。预授权记录必须来自真实负责人/维护者，不能由执行 AI 编造。
