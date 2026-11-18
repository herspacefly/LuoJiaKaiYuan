# T-C08 作者自查（不是独立评审）

作者：协助 PYbCu 的本任务 AI。服务源码 `2b5dbcee147fab555cceb27b0b432f6396154232`；D05 采集源码 `8bc80d7e98ab60e78dd5710cf164a155a9aad189`。两次间只调整 C08 原生采集脚本，核心服务未变。

- 范围：从默认基线 ab653cb 新建唯一 C08 分支；只改 C08 服务/服务内测试、C 的入口 README、契约及本任务三份交接/证据；没有夹带 C09 开发或修改 B/D 源码、现役配置。
- 身份：HTTP 复用 C03 实时身份/仓库 ACL/Origin/CSRF，拒绝客户端角色字段和伪身份头；评审与例外角色从私有策略读取，作者/同自然人不能自批；消费时重查原 Gitea grant、身份和 repo ACL。
- 绑定：不可回退 generation，换回旧 SHA 不恢复旧授权；未解决事项随候选继承；四类证据必须精确匹配 repo/head/base/candidate/policy/tool/rule/workflow/intelligence 和来源/时效；台账与报告摘要被篡改即拒绝。
- 授权：有限例外精确到 finding/候选/期限、分离 governance/security；真实密钥/恶意包不能豁免。nonce 先烧掉再外部写入，错误和未知不退款；在本地 Git prepared ref 锁内再次验证授权，失败显式 abort 清锁。
- 真实来源：只接受同一 C04 控制器持有的 RuntimeProof，对 Task/Report/Completion/Worker/lease/job/container/input/digest 对账；再次查询可信 daemon 的实际残留。真实清理失败被拒绝，原生 partial/unknown 和无 C08 assignment 不晋升 Evidence，真实报告共 8 份，合并许可 0。
- UI：Jinja 自动转义；没有公共登记报告、issue permit 或 execute HTTP 路由；merge request 的 202 不是原生 PR 已合并，生产状态始终包含 ATOMIC_PLATFORM_CONTROL_UNAVAILABLE。
- 已修复：dict.items 模板碰撞；prepared Git 事务异常的 ref 锁残留；旧 SHA 复活；事项跨候选丢失；评审撤权后仍有效；Git 文件名转义使采集报告保存失败；固定采集器误指旧 B05 部署。对应反例和真实失败原件保留。
- 本地：44 项 C08、75 项 C04 组合、44 项 C03 回归通过，另有 10 项真实本地 Git/签名组件检查。服务身份/证据是可信合成替身，不能当真实平台联调。
- 真实：D05 独立临时栈通过；B05/D08 固定原生 Webhook + CI/扫描/销毁采集通过。后者 Workbench 返回连接关闭（退出 5），只读复查服务端已正常退出、日志与 PASS 文件齐全，未因此重复作业；没有虚填该远程调用退出 0。
- 未通过：同一个完整 C08 候选的全必需报告，以及 Gitea 全写者原子许可消费/原生 PR 状态一致性。SC-24 的平台管理员/全入口旁路和 SC-25 的原生最终合并 NOT_RUN；没有独立评审，当前不能 Done。
