# T-C03 PR #23 技术评审

评审日期：2026-11-15（Asia/Shanghai）。评审者为当前 Codex 会话，原 PR 实现者为 PYbCu 的任务会话。评审覆盖原始 head `caf4d70bfe5280bea9ac82eb6b26743c46341327`，并在同 PR 实现下列修复。修复的测试与真实复验由当前会话执行；这不是 B/D 人类成员的签名或另一个独立修复复核者的批准。负责人本次明确委托评审、修复、合并和清理，见 [授权](user-authorization.md)。

## 发现与处理

| 严重度 | 问题与影响 | 根因与处理 | 回归证据 |
| --- | --- | --- | --- |
| P2 | 非 ASCII state/CSRF 返回500，不能稳定表达输入被拒绝 | Python compare_digest 的 str 形式仅支持 ASCII；比较 UTF-8 bytes，分别保持400/403 | 原代码新增回归5项共10个失败断言，见 review-red-tests.txt；修复后44项通过 |
| P2 | readiness 对2xx空数组/缺失或非法version仍返回ready | 只检查HTTP成功；增加响应结构与非空版本检查，错误503 | 5种畸形响应全部503，合法版本200 |
| P2 | OAuth交换网络故障或上游/user故障误报401 | 捕获所有异常统一当认证失败；传输/依赖错误503，实际授权失败仍401，不创建grant | 交换连接故障、上游503与TLS不受信任均拒绝且返回503 |
| P2 | Squash并删除任务分支后，新clone缺少被测source对象，交付检查将无法核验 | 保存基于公共基线的任务历史bundle；检查器仅在临时bare副本解包，核对真实文件SHA256，不修改工作库对象/refs | [无原任务对象的基线clone检查通过](archive-recovery-check.json)，原refs和对象库未改变 |
| P3 | 启动示例遗漏backend TLS参数；交付检查器固定显示待评审 | 示例补齐与service相同的证书参数；验收输出读取实际记录 | 命令/模板人工对照、交付与Schema检查 |

未发现可复现的身份冒充或跨库放行。没有删测试、降低TLS/ACL或扩大OAuth scope；保留历史失败，真实新报告须绑定修复后的实际提交。

## 身份与部署核对

- 登录只使用固定Gitea origin及精确回调，Authlib S256 PKCE；state绑定当前会话且数据库条件更新只消费一次；登录轮换SID。
- Cookie为__Host-/Secure/HttpOnly/Lax，无Domain；状态修改要求精确Origin及CSRF；旧Cookie不能恢复已删除grant。
- 服务端只保存Fernet密文访问令牌，不建密码库、不保留refresh token；grant绑定实例/client及稳定用户ID，绝对期限不超过30分钟。
- 每请求重验/user，每对象重验稳定repository_id及pull/push权限；无权404、原token撤销401、依赖故障503，不缓存跨请求许可。
- 专属integration库与角色，无Gitea表访问；service模板是专用非root用户、只读系统与私有可写目录；代理到服务须TLS并保留Host，不能依赖客户端forwarded身份。
- 真测只新建固定无害的临时Gitea/PG/Caddy，端口仅loopback，数据库不发布端口，测试控制器不获得现有平台的凭据；不部署长期服务、不执行用户仓库代码。

## 当前判定

APPROVED_LIMITED_DEMO：源码 `d9b64a89021c082f5f07b4ac2766a711608ae017` 的44项C03检查、44项C02回归和53项服务器真实检查均通过，临时资源清理通过。原作者实现由本会话评审，修复由本会话实施并验证；负责人已委托本次评审、合并和清理，按该专项授权结项，不宣称另有修复独立复核者或B/D人类签署。

本任务结论只覆盖会话/权限服务的单服务器受限演示。C04任务/报告、C08最终ref、任意不可信代码与整体AC-AUTH/AC-PLATFORM仍按各自任务验收。
