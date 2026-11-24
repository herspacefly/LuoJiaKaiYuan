# T-A08 阻塞

- **联调、验收 / D07**：尚无 `docs/planning/ai-handoffs/T-D07/handoff.json`、P0/安全专项审计及独立演练记录。D 按原任务提供实际源码、真实/替身/未覆盖映射、情报时效和独立评审；A 核验后才开始 T-A08 真实复现。开发资料整理与本地检查继续完成。
- **验收 / 本任务复现和独立评审**：另一成员尚未在空白演示项目执行启动、正反例、销毁、恢复及升级后策略复验；本任务非作者评审未取得。前置就绪后按 `docs/releases/single-server-demo/reproduce.md` 执行，由任务 AI 修复发现的问题；成员只需提供资源、执行/评审记录。当前均为 NOT_RUN，不能用 B07 历史 PASS 替代。

- **联调 / 服务器通道**（2026-11-24）：Workbench `exec` 连续 3 次失败（session resolve EOF、TLS 握手超时）；SSH 备用入口报告主机密钥变化，服务器现提供 ED25519 `SHA256:whHUUW33GvU/YPxjmkVQXP+mdjsi+g57erXDJSAUqUE`，与 `~/.ssh/known_hosts` 第 8 行记录不符。可能是实例重装/换密钥，也可能是中间人，未接受新密钥。解除：A 在阿里云控制台核实指纹或确认重装后更新 known_hosts，或恢复 Workbench。本任务尚不需要在服务器执行，D07 就绪前不影响开发。

本轮没有其他部署版本或危险实验待办。开发和远程推送无阻塞；[Draft PR #39](https://github.com/herspacefly/LuoJiaKaiYuan/pull/39)已创建，等待上述联调/验收条件。
