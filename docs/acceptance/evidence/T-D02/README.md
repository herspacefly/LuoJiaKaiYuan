# T-D02 核心权限证据

本轮仅验证单服务器受限演示的 Gitea 核心权限。使用 B03 的严格一次性实例配置与 C02 客户端；只造临时账号、公私仓库、纯文本提交和原生 PR，不操作已有用户数据或云服务器。

## 当前证据

2026-11-14 正式结果：**174/174 真实检查 PASS、33 项本地检查 PASS、资源清理 PASS**。被测干净源码为 `6bedf6ca4b189c6d34d6559305ed09142b988380`，20 份输入 hash 与当前文件/Git blob 一致，见 [真实报告](real-permissions.json)和 [交付校验](delivery-check.json)。开发排查保留在 `history/`，其中 dirty 源码或局部运行不替代正式报告。

[PR #20](https://github.com/herspacefly/LuoJiaKaiYuan/pull/20) 已按2026-11-14用户专项授权合并，T-D02本轮核心ACL Done。implementation_ready/integration_ready/acceptance_ready均为true。独立AI复核通过；人工签署未冒填，专项授权替代本任务等待条件，详见 [结项记录](closeout.md)。

| 交付 | 文件 |
| --- | --- |
| 实现、复跑条件及安全边界 | [测试说明](../../../../tests/integration/permissions/README.md) |
| 本次本地单元与合成反例 | [单元输出](unit-tests.txt) |
| SSH 拒绝信息回归的先失败证据 | [RED 输出](ssh-denial-red.txt) |
| 真实角色请求及 ref/数据归属 | [真实报告](real-permissions.json) |
| 来源、覆盖与交接 Schema | [交付校验](delivery-check.json) |
| 文档与相对文件链接 | [静态检查](document-check.json) |
| 非作者 AI 技术复核 | [复核记录](ai-review.md) |
| 三份交接 | [PROGRESS](../../../planning/ai-handoffs/T-D02/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-D02/BLOCKED.md)、[handoff](../../../planning/ai-handoffs/T-D02/handoff.json) |

## 固定检查范围

| 分项 | 必需组合数 | 实际操作 |
| --- | ---: | --- |
| 五角色 × 公私库 × Web/API/HTTPS/SSH × 读写 | 80 | 原生页面读/新建文件、API 读/新分支、真实 clone/push；核对内容归属与 ref |
| 账号边界、设置、合并和越界管理 | 36 | 4 个非站点管理/非组织 owner 身份；20 设置检查、10 审批后合并、提权及未分配私库反例 |
| 撤权 | 36 | 原 Token/cookie/key 重试；私库隐藏、公库仍可读，API/HTTPS/SSH 写入拒绝且 ref 不变 |
| 保护分支 | 16 | write/admin、HTTPS/SSH、公私库的已签名直推与真实非快进 force push；同候选未保护分支可接收 |
| 错误 key、撤 Token、上游停复 | 6 | 错误 key 私库 push、同 Token 撤销后 API/HTTPS 和私库 push 拒绝、SSH 独立正控、真实停止/恢复自有 Gitea |

匿名 SSH 无注册密钥时拒绝认证；公开仓库的匿名读取通过 Web/API/HTTPS 验证，非成员注册密钥可读公开仓库。不会把网络/TLS 失败当 ACL 拒绝。

四个角色 Token scope 相同，均可写对应 API 类别；SSH key 也不是只读 key，实际权限由仓库 ACL 决定。保护分支候选在 Gitea API 显示签名验证通过，账号通过官方 Web 挑战证明 SSH 私钥所有权，避免签名失败掩盖 push 保护。所有密钥和挑战只在临时实例/内存中使用。

## 前置与环境

| 前置 | 已核对交接 | PR |
| --- | --- | --- |
| T-A05，开发 | `c10fdd6c82f1a4cfe881101a7428730fd0aa5f4b` | [#11](https://github.com/herspacefly/LuoJiaKaiYuan/pull/11) |
| T-C01，开发 | `e9c759d8d972b00fcfe1cab84012c42e69c95344` | [#6](https://github.com/herspacefly/LuoJiaKaiYuan/pull/6) |
| T-B03，联调/验收 | `eb4fac9d89a5c31fabd1b2302c872dff98958e0d`，合入 `4fcb0a544f7a42fdff200fbfa97e2a44c63c6ffa` | [#17](https://github.com/herspacefly/LuoJiaKaiYuan/pull/17) |
| T-C02，联调/验收 | `9229a63ad59867062eb97bb3b3e7660e73ef77e1`，合入 `926d792bfca00aa582b814caaef80d46e6059e66` | [#12](https://github.com/herspacefly/LuoJiaKaiYuan/pull/12) |

本次环境为 WSL、Python 3.12.3、Git 2.43.0、本地 Linux Docker Engine 29.9.2；Gitea API 必须返回 28.3.0。镜像按 B02 锁固定为 Gitea 28.3.0-rootless、PostgreSQL 17.11-bookworm、Caddy 2.11.9 及其 linux/amd64 digest，报告保存实际使用的摘要。通过命令级 `DOCKER_CONTEXT=default` 使用本地 Engine，不更改全局 context。

临时 project 沿用 B03 guard 的 `luojia-b03-collab-` 随机前缀，task_id 明确为 T-D02。只删除该随机项目及其凭据工作区；预先存在的 B02 停止实例、卷与恢复资料均保留。

## 排查与边界

已保留匿名私库写接口 404 预期、原生 Cookie 与 API 认证区分、SSH `has no "write" permission` 分类、unit 权限与无序 units 数组、撤权报告组装及 SSH key 验证准备的失败证据。上游实现依据包括 [API 公钥 user 字段](https://github.com/go-gitea/gitea/blob/v28.3.0/modules/structs/user_key.go)、[SSH 提交签名验证](https://github.com/go-gitea/gitea/blob/v28.3.0/services/asymkey/commit.go)及 [units 序列化](https://github.com/go-gitea/gitea/blob/v28.3.0/services/convert/convert.go)。测试代码据实际行为修正，没有删除用例、跳过拒绝或降低权限要求。

核心权限结果不推出完整 AC-AUTH、可信合并门禁或 CI 执行隔离。C03 会话、C06 历史报告与 D09 跨服务撤权由相应服务接续，不重建 B/C 模块；扫描、模型调用与生产能力属于本任务范围外。正式 PR 独立评审与 AI 技术复核分别记录，不以 AI 复核冒签 B/C 的决定。新增运行依赖、数据库迁移、跨模块服务修复：无。

复跑命令如下。`run.py` 创建的随机实例在检查结束后自动销毁；人工评审只需核对源码及已保存证据，无须手写补代码。

```bash
python3 -m unittest discover -s tests/integration/permissions -p 'test_*.py' -v
DOCKER_CONTEXT=default python3 tests/integration/permissions/run.py --allow-disposable-write --report docs/acceptance/evidence/T-D02/real-permissions.json
python3 tests/integration/permissions/check_delivery.py --report docs/acceptance/evidence/T-D02/delivery-check.json
python3 docs/acceptance/evidence/T-A05/check.py
git diff --check
git diff --cached --check
```

当前终态：2026-11-14 用户专项授权后 PR #20 已合并、本任务 Done；此前待评审/Draft 描述为合并前历史。人工签署未冒填，现役结论与授权见 closeout.md。

合并后现役核验命令：`python3 docs/acceptance/evidence/T-D02/check_merged.py`。它先核对原PR head与Squash合并树完全一致、合并提交为当前HEAD祖先，再执行原20份源码/174格/交接检查；原始检查器供原开发历史复验。
