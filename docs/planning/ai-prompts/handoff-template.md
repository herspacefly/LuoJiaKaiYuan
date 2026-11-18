# 每项任务的统一交接记录

只在任务实际开始后，在 `docs/planning/ai-handoffs/<任务ID>/` 创建 `PROGRESS.md`、`BLOCKED.md` 与 `handoff.json`。不预建空任务，不在仓库根目录共用一份进度文件。AI 负责填写和更新，成员无需手写代码；测试证据仍放 `docs/acceptance/evidence/<任务ID>/`。

## 三份文件各做什么

- `PROGRESS.md`：不超过十行开工理解，之后记录输入/执行步骤/检查/下一步；引用对应接口、配置、测试及提交，不复制所有日志。
- `BLOCKED.md`：没有项写“无”；有项逐条写阻塞开发、联调还是验收，以及原因、可继续事项、解除人和操作。缺真实环境不能抹掉独立实现成果。
- `handoff.json`：供下一位成员或 AI 快速检查，结构遵循 [handoff.schema.json](handoff.schema.json)，字段见下表。本轮演示任务仍使用该结构，范围记录见下节；JSON 格式正确不等于真实前置通过，来源、权限、证据和评审仍须核验。

## 本轮演示任务怎样记录范围

每个任务沿用根目录的三份交接记录，不新增另一执行版本的子目录、状态或空占位。明确本轮为单服务器、固定受审样例的演示范围，填写真实分支/源码 SHA、实例、配置/镜像/工作流摘要与输入仓库/精确提交；未来产物不列入 artifacts。

checks 分别列单元、协议替身、真实集成、部署与人工复核；实际执行和销毁检查分开记录，缺真实环境或未执行时用 NOT_RUN/null 退出码，blockers 写具体接入步骤。原计划中已移出本轮的部署工作属于范围外，不写成待办或 NOT_RUN 阻塞；不能用替身代填本轮仍必需的真实检查。

本轮必需技术前置、真实检查和独立评审齐备后，可以在明示演示范围内记录 acceptance_ready=true/status=done；不要求等待另一部署版本。该结论不能扩大为生产、任意不可信代码执行或完整产品验收。reviews 仍需真实来源，作者不能预填他人批准。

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
| integration_evidence（可选） | 当前真实集成报告的仓库内相对路径；消费者需要显式选择复验报告时填写，例如 C09；不得使用绝对路径、反斜线或 `..`。缺省行为由对应任务检查器定义，不能默认代表已验证 |
| reviews | 评审者/角色、被评审 SHA、记录 URL/路径及 pending/approved/changes_requested；未取得记录不写 approved，作者 AI 不冒签 |
| blockers | develop/integrate/accept/remote 层级、对象原因、owner、解除步骤及仍可做事项；不是笼统“等联调” |
| collaboration | 跨模块具体文件、修改理由/接口影响、维护者、实施角色、评审者和已有授权记录；无项用空数组 |
| next | 下一角色拿什么、从哪一步继续，以及需要的环境/配置位置；不放凭据内容 |

来源 SHA 指被验证的代码，不必等于包含 handoff 的提交 SHA；最终记录提交、PR 最新 head 和必要复验结果在 PROGRESS/PR 说明中关联。模板/示例的 planned、null 不代表任何任务已经开始或通过。

所有交接都须通过同一 Schema。额外范围、测试计数、合并授权与传输异常放在 artifacts 指向的证据中；不要以未定义字段代替合法 reviews，也不要把授权方式写成新的 pr_mode。历史批准只绑定实际评审 SHA，后续修复没有新的人类批准时如实保留该限制。

在已安装 `jsonschema` 的项目检查环境运行 `python3 scripts/check_handoffs.py --self-test`，会遍历全部任务交接并检查 11 个拒绝样例。既有锁见 [C08 检查依赖](../../../services/integration/c08/requirements-check.lock)；该命令只做结构检查，不连接平台或替代证据验收。A05 历史检查仅覆盖 A05 自身交接，不能代替本检查。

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

开发接收方核对产物真实存在、输入 SHA/接口版本一致、适用本地检查通过；可以继续写代码，不等于可以执行任意上传内容。联调接收方再核对实例、网络、版本、资源和身份；本轮 CI/扫描按 [README 的单机演示范围](README.md#本轮共同目标单服务器演示版本)，先有 B04 固定基础探针与 D 独立复核，再运行 B05 受审样例。验收方按卡内技术前置和本轮受限范围核对真实结果及独立评审，不接受假状态、过期证据或把范围外部署条件带回本轮。

未合并 Draft PR 的代码可按双方约定的 SHA 用于开发准备；不能将该分支结果直接记为已集成验收。若依赖更新 SHA/Schema/规则，应重跑受影响检查并更新接收状态。

## 跨模块修复：预先一次说清，不逐文件重复审批

在 collaboration 写明具体文件/接口/维护者/实施者/评审者及同意记录。授权内的任务 AI 完成相关实现、配套测试和文档；无需成员补代码。缺授权时先交复现、可应用补丁和影响说明，维护者的 AI 接手修复，提出方回归。不能让两个 AI 同时覆盖共享 Schema、锁文件、策略或公共任务表。

任务分支/PR 推送已授权；修改别人的目录、远端保护/权限等不会因写了 collaboration 而自动获权。预授权记录必须来自真实负责人/维护者，不能由执行 AI 编造。
