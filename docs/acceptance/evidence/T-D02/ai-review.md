# T-D02 非作者 AI 技术复核

日期：2026-11-14（Asia/Shanghai）。审阅者：独立子代理 `/root/independent_review`，未编写本任务实现；本记录为 AI 技术复核，不能代替 B/C 成员或 GitHub 的正式批准。

被审源码：`6bedf6ca4b189c6d34d6559305ed09142b988380`。PR：[Draft #20](https://github.com/herspacefly/LuoJiaKaiYuan/pull/20)。结论：本轮受限核心 ACL 源码与证据未发现待修技术阻断；正式非作者及权限领域评审仍为 PENDING，任务不据本记录标 Done。

实际独立执行：

| 检查 | 命令或调用 | 结果 |
| --- | --- | --- |
| 单元与合成对抗 | `python3 -m unittest discover -s tests/integration/permissions -p 'test_*.py' -v` | PASS，33 项；合成 Git/HTML/报告输入不是平台实测 |
| 差异格式 | `git diff --check` | PASS |
| 正式真实报告离线核验 | 下方 Python 调用 | PASS，20 个当前文件及其源码 Git blob 的 SHA-256 一致，80 核心格与 94 专项格完整、无失败或未运行格 |

```bash
python3 - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tests/integration/permissions')
import check_delivery
report = json.loads(Path('docs/acceptance/evidence/T-D02/real-permissions.json').read_text())
print(check_delivery.validate_report(report))
PY
```

实现代理执行的[真实报告](real-permissions.json)为 `PASS`，174 项，`source_dirty=false`，绑定上述源码 SHA；清理单独为 `PASS`。运行时间为 2026-11-14 07:54:02–07:55:32 UTC，报告环境为 Linux Docker Engine 29.9.2、Gitea 28.3.0。我审阅了该报告及其来源绑定，没有独立再次启动 Docker 或执行第二套真实平台检查。

已核对的关键控制：

- bootstrap 与四个登录测试身份分开；测试身份均非站点管理员或组织 owner。Token scope 相同，SSH key 均允许写入；组织写 scope 使提权负例实际进入 ACL 检查。scope 的适用范围与[官方说明](https://docs.gitea.com/development/oauth2-provider/)一致。
- 五身份覆盖公私库的 Web/API 读写与 HTTPS/SSH clone/push，核对仓库归属、内容或 ref；拒绝不能由网络、TLS、CSRF 或泛化表单错误替代。匿名 SSH 使用未注册 key；公开库匿名读取通过 HTTPS/Web/API 验证。
- 撤权沿用原 Token、cookie、SSH key，私库读写拒绝且 public 保持可读；撤销 Token 后原值的私库 push 被拒、ref 不产生，独立 SSH key 仍可读。仓库管理员不能读取未分配私库，writer 提权失败且有效权限不变。
- 保护分支候选由相应 actor 签署、API 验签通过，并先以同候选和协议成功推送未保护 ref；真正非快进 force push 与 direct push 均被拒，`main` 不变。个人 SSH key 先完成原生所有权证明，保留[上游只接受已验证 key 的要求](https://github.com/go-gitea/gitea/blob/v28.3.0/services/asymkey/commit.go)；key 所属用户按[实际 JSON 字段 `user`](https://github.com/go-gitea/gitea/blob/v28.3.0/modules/structs/user_key.go)核对。
- 合并负例仅把精确的权限错误视为 ACL 拒绝，随后由获权 actor 用同一 PR/提交/请求完成正控制；其他 405 不放行。[上游合并路由](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/repo/pull.go)区分这些原因。异步 readiness 只使用有截止条件的 GET，候选改变或超时失败，不重复 POST。
- 团队 `units` 仅按顺序无关的语义规范化，保留元素及重复，`units_map` 和仓库权限继续精确比较；[上游转换代码](https://github.com/go-gitea/gitea/blob/v28.3.0/services/convert/convert.go)直接枚举 map keys，现场也记录了顺序变化。
- 复用 B03 原 guard、锁定镜像、随机独立资源及回环入口；关闭 Actions/hooks 等执行入口。上游不可达使用停止本任务 Gitea 的真实故障，C02 客户端返回 502 错误；恢复后原客户端正常。报告先置 FAIL，缺格、失败、源码不一致或清理失败不能变绿。

本结论限于固定无害数据的本地核心 ACL。C03 会话、C06 报告和 D09 跨服务授权由相应技术依赖接续；CI 隔离、扫描、模型及生产能力不由本记录推导。下一步由 B/C 对 PR 的平台权限与 API/撤权语义进行正式非作者领域评审；本 AI 不代签或合并。
