# T-C07 执行与交付记录

1. 目标：按当前 C07 卡继续 PR #14，完成单服务器受限能力实验；不实现后续 B08/C08 控制器。
2. 基线：`edc4a95e9c6e3360ca952ea2f2fcdb8ca567e448` 已正常 merge 到原公开任务分支，保留历史。
3. A05/B02/C01/D03 及新版 B04 已有真实交接；B04 源码 `05d7d015f3307299c56012d62d7e90a59d069310`。
4. 2026-11-13 用户明确授权本任务必要配套、自主合并与精确清理，见 shared-demo/user-authorization.md。
5. Workbench 已核对服务器 root 身份和现有三服务健康；不开放现有平台写入口。
6. 68 项本地单元/协议/可信 Git 回归与静态检查通过，受验实现 `a72990945b9311238037a76e199edf5561ff6b7a`。
7. 真实固定接收首写/拒绝/混合批次/重同步/重启及 API 文件正反例通过；3 类固定故障注入拒绝且引用不变。
8. 原生错误 head 字段 409；准确 head 可合并。同名状态来源和 pre-receive 读后写方案均被真实反例推翻，完整可信门禁 NO_GO，入口保持关闭。
9. 19 类 HTTP 维护拒绝、SSH 配置关闭、临时容器零残留、原平台原 ID 健康与关闭边界均复验；历史失败保留。非作者最终材料复核 APPROVED，本轮能力实验限定 Done；PR14 已 Squash 合入 `00473eb5`，C07 远程/本地任务分支、本轮临时文件和专用 runtime 导入镜像已按清单清理；可恢复历史与证据保留。

## 历史记录

以下为历史发布记录，前置缺失和40项测试描述只代表2026-11-08：

2026-11-08：完成独立services/integration/c07模块、docs/contracts/c07-experiment协议/Schema/示例和B平台联动稿，未改C02/共享tests/infra/正式C01契约。初次新增测试多行with语法错误导致导入FAIL，修正后33项通过；补充安全边界后40项PASS，未删/跳测试，test-first-run.txt保留首次成功日志。

2026-11-08：真实coverage命令输出BLOCKED/退出2（预期），37案例NOT_RUN、21入口NOT_PROVEN_KEEP_CLOSED；未执行Gitea接收/伪状态/管理员/升级。40项单元/协议替身及本机可信Git合成对象测试通过；Schema/样例/SC映射/AST/JSON/TOML/格式/链接/handoff完整Schema通过，选定敏感值模式扫描无命中。Git HTTPS仍认证失败，已认证GitHub连接器实时核基线/分支；只发布本任务增量，导入历史不是待推提交。

2026-11-08：已通过认证GitHub连接器发布唯一任务分支codex/T-C07-PYbCu-boundary-probes及真实Draft PR #14：https://github.com/herspacefly/LuoJiaKaiYuan/pull/14。目标herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，主体66bb812d519212cf0416d9e14878a3114be89e30，tree2f68b2836864f6174f224952807bb0121062662c与本地被测树一致；26文件增量，父bb40e0a，未推导入历史。实际发布账号PYbCu，未自批自合/更改权限。

记录回填通过完整handoff Schema和git diff --cached --check；source_commit指被测主体，记录自身不无限自引用。Git HTTPS仍认证不可用但连接器交付成功，两者分别记录。40测试与本次静态检查已通过；只改交接后不机械重跑未改代码的单元测试。真实37案例与非作者评审NOT_RUN，21入口未证明可用；C07未Done，当时等待B02/B04/D03及目标配置后由C AI继续实现/测试/修复。
