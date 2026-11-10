# PR #17 修复复核

日期：2026-11-10。原审查 head：`bd49f4713fba3119552a6da401ba843163afb746`。本轮 Codex 兼任修复者与技术自检者，不属于独立人工评审；结项方式见 [负责人专项授权](user-authorization.md)。被验证实现的精确 source commit 由 [handoff](../../../planning/ai-handoffs/T-B03/handoff.json) 记录。

| 问题 | 修复与实际证据 |
| --- | --- |
| 前置失败保留旧 PASS | 运行前原子写本次 FAIL；Engine/策略/已有目录/异常回归均更新为失败；运行前已可读取 FAIL，外来工作区保持不变 |
| 强推样例仍是正常快进 | 使用写者 SSH 密钥签名的无父提交；本地验证其不是 main 后代且签名有效；真实强推被拒，main SHA 不变 |
| 缺 REP-03/05 | 真实读者登录浏览目录、README、两次提交历史与新增文件 diff；blame 第 1 行必须将准确内容绑定到已知提交，API 提交作者与本地一致；错误内容/错误归属的替身被拒 |
| 站点管理员掩盖团队权限 | 独立 bootstrap 初始化；b03-admin 非站点管理员、非组织 owner；管理已分配仓库、拒绝未分配私有库、撤出团队后访问被拒；显式权限重算后恢复 admin 能力 |

最初新增的五项回归对旧实现为 1 failure / 4 errors；Linux Caddy 文件权限与管理员团队 payload 分别新增一项 RED，修复后全部通过。完整本地测试 114 项 PASS，其中 B03 33 项；真实演练 15 PASS / 2 后续 NOT_RUN，资源清理 PASS，见 [验证索引](verification.json) 与 [真实报告](collaboration.json)。

## 实际联调中解决的兼容问题

1. Linux 以 UID1000 创建的 0600 Caddyfile，不能被丢弃全部 capabilities 的容器 root 读取，代理启动日志明确为 permission denied。仅将无秘密的 Caddyfile 设为 0644，外围目录维持 0700，app.ini 和密钥保持 0600；真实重跑恢复健康。
2. Gitea 28 的非空 units/units_map 会启用单元授权、清除仓库级权限；原管理员账号的站点权限掩盖了这一点。管理员团队改为仅传 permission=admin，真实普通账号配置仓库成功。依据：[固定版本团队 API 源码](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/org/team.go#L145-L173)。
3. Gitea 28.3.0 AddTeamMember 未重算移除时删除的管理员访问记录。重新加入后不能直接声称管理权已恢复；对本次单成员临时团队通过正式 API 将权限降为 read 再恢复 admin，触发重算，并要求回读 permissions.admin=true。依据：[固定版本成员恢复源码](https://github.com/go-gitea/gitea/blob/v28.3.0/services/org/team.go#L226-L286)。不写数据库、不修改上游或正式实例。
4. blame 页面显示提交关联的头像与提交链接，并不保证包含 Git 原始作者文本；改为验证具体行的提交链接，再与 API 的原始提交作者对照，避免用页面导航中的 SHA 误作行归属证据。

## 结论与接续

四项审查问题已修复，本机 B03 核心分项具备本轮实测证据；按负责人授权完成本任务结项。D 的具名人工评审未执行，不声称已取得。D02 可据此扩展权限回归；B05 的作业执行仍须 B04；C07/B08/C08 门禁、完整 AC-CORE/AUTH、安全发布与生产验收保持原边界。
