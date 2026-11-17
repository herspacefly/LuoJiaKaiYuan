# T-C09 进度

1. 基线 43888881b1428ec114acfd30f5dc956298236fd9；受测源码 85d1ddd44170c37b1efa6b292e8b3927adc8a8d5；分支 codex/T-C09-PYbCu-moderation。
2. 实现：完成举报/去重限流、受限工作台、A/D 双人决定、CSRF、快照、申诉恢复与审计；复用 C03/C04，不建密码库。
3. 本地：C09 37、C03 44、C04 原版与组合各 75 项通过；源 SHA 与精确命令见 handoff.json。
4. 真实集成：130 项检查、240 条入口观察通过；覆盖原生 OAuth、独立 PostgreSQL、Web/raw/archive/REST/Git HTTP/SSH 与 C03/C04 ACL。
5. 作者自查：通过；修复原生 301/Location 泄漏、Git 别名规则、目标/案件锁顺序和未清理 C04 作业边界；保留历史 FAIL。
6. 本轮临时容器/网络/卷已清理、原服务保留；报告为 real-integration.json，C04 合成报告只测 ACL，不算扫描结果。
7. 独立评审：pending / NOT_RUN；acceptance_ready=false，不标 Done、不自批自合；无开发或联调阻塞。
8. 唯一任务 PR #31：https://github.com/herspacefly/LuoJiaKaiYuan/pull/31（普通 review，未合并）；A/B/D 接口、配置、迁移恢复和下一步见服务 README、契约及 handoff.json。
