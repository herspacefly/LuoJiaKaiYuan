# C04 PR #25 复核与修复

本次由负责人授权在原PR修复、验证、合并和清理，结论仅适用于单服务器固定受审无害输入演示。

## 发现与修复

P1：创建和取消任务只检查pull读权限，未调用C03的write=True；执行期也未检查用户是否仍有push权限。只读成员可触发写操作，用户降权后旧任务仍可执行/回写。

在app.py的创建/取消入口复用require_repository(..., write=True)，ledger.resolve对携带用户grant的任务要求当前push权限，因此领取、输入、续租和回写共同拒绝降权身份。事件任务仍使用专用只读凭据。未修改C03/B/D实现、保护配置或安全阈值。

新增4项回归先运行原实现，4项均失败（见review-acl-red.txt）；修复后本地75项通过，C02/C03各44项通过。真实协议新增只读提交拒绝、降权取消拒绝、降权回写拒绝，并通过真实Gitea权限变更验证。命令、退出码和证据摘要见checks-manifest.json。

真实作业首次复跑64项和7个作业均符合预期，但与协议套件末尾清理重叠，original_containers_preserved=false导致总结果FAIL。该失败保留于review-workers-overlap.json；两套套件改为串行执行，未删除检查或放宽容器保留条件。服务说明同步此顺序。

## 评审与授权来源

原提交d76410b7e1c0a1dab8a477982eec8e30e2a8fab4已有herspacefly的APPROVED：[GitHub评审](https://github.com/herspacefly/LuoJiaKaiYuan/pull/25#pullrequestreview-5910915587)。该批准不冒充对后续修复的人工签署。本次Codex复核和回归针对a5eeb51aab93a76afb83024c03fc7d646f4ee542；负责人当前会话明确授权自行修复、验证后merge及清理。本轮按此授权结项，不新增或冒签人的批准。

采用merge commit保留受验源码和全部修复提交的可达性：交付检查器核对source_commit祖先及逐文件摘要；Squash会丢失该祖先关系。保留原始作者检查和review-history历史证据，最终入口使用本次报告。

## 边界与对接

PR #25 原验收的所有结果gate_eligible=false。CI成功只表示固定作业按预期运行，D08单类secret结果不代表SAST/SCA/恶意包覆盖完整；整体partial/unknown，命中为block。D05、C08最终ref许可、生产和任意上传均未在本次验收，也不因C04完成自动解锁缺前置的任务。

PR #35 于 2026-11-18 获负责人明确批准七条原创规则及对应 profile 后，实际重扫和一次性真实 Gitea/PostgreSQL/mTLS 联调已完成。C04 私有 C08 assignment 的 SAST/SCA 报告均为 `coverage=complete`、`verdict=pass`、`cleanup=confirmed`，连同 CI/D08 进入同一 C08 候选的门禁账本。新报告及原始字节摘要见 [C04 摘要](c08-approved-profile.json) 和 [C08 当前证据](../T-C08/README.md)。普通 C04 API 的 `gate_eligible=false` 及 PR #25 历史证据保持原有含义。现役平台部署与独立验收未据此完成。

B/D可按docs/contracts/c04-durable-tasks.md对接持久任务、mTLS控制器、job/container/输入绑定和分层报告；无需为C04另补交接或修改现有B/D代码。
