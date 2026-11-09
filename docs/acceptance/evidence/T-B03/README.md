# T-B03 核心协作证据

日期：2026-11-09。目标：使用一次性公私仓库和匿名、非成员、读者、写者、管理者五类角色，真实验证核心协作与权限，不修改 B02 主实例或远端 GitHub 权限。

## 本轮结果

| 证据 | 环境 | 结果 |
| --- | --- | --- |
| [collaboration.json](collaboration.json) | Docker Engine 29.9.2 / API 1.56，arm64 宿主模拟 `linux/amd64`，Gitea 28.3.0 | `PASS`；随机项目和凭据工作区清理 `PASS` |

真实覆盖包括：组织/三支团队、公私仓库；角色 scope 和 API 权限位；HTTPS/SSH clone/push；分支/tag/fork；真实生效的 Issue/PR 模板；Issue 标签、负责人、里程碑、评论、关闭/重开；保护分支；直推/强推/越权反例；作者自批拒绝、审查请求阻塞、独立批准；禁用合并方法拒绝；Squash 的单父提交、tree/内容及服务端 SSH 签名；团队撤权与恢复。验证过的合并 SHA、逐项结果及输入摘要均在 JSON 中。

以下仍为 `NOT_RUN`，不影响 B03 核心分项的真实结果，但禁止据此宣称完整 AC-GATE/AC-PUSH：

- T-C08 尚未提供可信检查来源、候选绑定、反重放和最终 ref 授权；
- T-C07/T-B08 尚未提供所有写入口的统一 receive 防护；
- 生产/跨机、扫描/CI 和完整验收不在本次一次性 profile 范围。

## 复跑

```bash
python3 -m unittest infra/platform/test_collaboration.py
python3 infra/platform/verify_collaboration.py --check-policy
python3 infra/platform/verify_collaboration.py \
  --report docs/acceptance/evidence/T-B03/collaboration.json
```

前两项是本地单元/协议替身与静态策略检查；第三项才是真实 Docker/Gitea 集成。任何失败、过期报告、清理失败或缺少覆盖都不得放行。独立评审须核对本任务 `source_commit`、报告中的输入摘要和代码实际摘要一致；作者 AI 不代签。
