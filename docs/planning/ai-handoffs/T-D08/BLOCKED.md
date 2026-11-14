# T-D08 分层受阻

开发：无。固定规则、对象/历史协议、工具适配、脱敏/结果校验与本地回归已交付。

1. **联调**：B04现行准入仅允许probe.py，`infra/scanner/isolation-profile.json`仍为contract_only_not_executable，未有scanner专用镜像/只读输入/报告通路/清理实测。B维护，D AI可实施；已交`docs/acceptance/evidence/T-D08/bc-configuration-proposal.md`具体文件方案，跨目录授权问题已提出。B确认该文件范围、C核对接口并由非作者审查后，准备及激活专用profile，D在其中继续D03真实扫描。不能借probe准入运行scanner，不能在宿主补跑。独立开发不受影响。
2. **验收**：本任务原生Gitleaks正负/ignore/历史/故障/预算及AC-ISO分项真实检查NOT_RUN；非作者评审pending。D AI负责运行/修复/证据，B/C提供专用profile与接口评审，非作者给明确SHA上的真实评审记录后再判本轮Done；不要求补代码。B08正式refs接线属于下游任务，不在D08中冒领完成或整项等待。

无远程认证阻塞（JJLR7有效）；不列范围外部署/危险实验/生产开放为当前受阻。
