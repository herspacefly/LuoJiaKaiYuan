# T-C09 举报与受控处置

版本 `c09-moderation-v1`。复用 C03 的 Gitea OAuth、服务端会话、实时身份、CSRF 与独立集成数据库，以及 C04 的确定性任务/报告 ACL；没有第二套密码、自动删库、永久封禁或 AI 决定入口。

本轮只支持登记过的**私有个人临时库**、独立托管账号、少量直接协作者和固定无害内容。组织/team、公有库以及未核验的分发能力不进入处置；它们不会被记作已限制。站点管理员、宿主与控制面服务属于受信边界，本实现不声称限制这些主体，也无法收回之前的离线 clone。

## 行为与权限

- 举报前实时验证当前 Gitea pull ACL；未知和不可访问库均返回 `404 NOT_FOUND`。举报者只能按不透明 ID 查看自己工单的 `id/status/created_at`，不能读目标、附件、审批链或他人身份。撤权后仍可看这份最小受理状态；库/任务/扫描报告仍实时核验 ACL。
- `Idempotency-Key` 必填；相同请求重用，不同内容冲突。语义去重；每个已认证账号每小时最多写入 5 个新请求键，不信任 IP 头。全局最多 10000 条在保留期内的请求键/举报。PostgreSQL 种子行锁串行执行预算检查。
- 案件工作人员由私有策略按 Gitea user ID、角色、自然人和 repo ID 指派；Gitea admin 不自动获得案件权限。A 提交、不同且无利益冲突的 D 复核，证据摘要、快照、策略、版本和有效期绑定。作者/举报者不能决定自己的案件。研究、普通漏洞、疑似滥用不能直接限制；必须人工分类 confirmed_abuse。
- 初始决定和执行分离。浏览器没有执行/捕获 ACL/管理凭据路由。控制器在同机私有文件锁内执行，C04 领取和处置共用目标行锁；新任务不能跨过 restricting 状态领取。现有 running 作业没有受信清理证明时拒绝执行，不能上传一个 cleanup 字段绕过。
- 处置先核对快照，再通过 Gitea API 转移给专用托管账号并移除原协作者。每个已开放入口实际拒绝后才标 restricted。失败保持 restricting，记下具体错误，不伪造完成。与快照冲突的新授权不会被静默覆盖。
- 原所有者可用 `/platform/api/v1/abuse/ui/appeals` 申诉。恢复还需 A 和不同于原决定人的 D 复核，恢复权限取原快照与私有当前授权上限交集，停用/撤销账号不恢复。验证失败尝试重新托管限制，并明确记录补偿是否完成；未完成不能显示 restored。
- 审计为事务内只追加、按案件串联的哈希链；普通 API 不提供写删审计。它能检查链不一致，不能抵抗宿主或数据库管理员重写整条链。

Gitea 转移会保留旧地址重定向，因此原生 ACL 之外还必须配置精确目标网关，统一拒绝 Web/REST/Git `.git` 别名的重定向并移除 Location。模板为 `gateway.Caddyfile.example`；关闭额外入口的规则在目标代理之前。测试将配置摘要绑定快照并验证旧/新地址，不能仅依据 301 认为已经拒绝。模板只在一次性环境实测，未修改现役 B08。恢复后原生 SSH 别名仍按同一仓库的当前 ACL 解析：合法所有者/降权读者可读取同一个固定提交；已撤权及外部账号在两个名称下均须被拒绝。HTTP 旧别名仍统一拒绝。

## 安装、迁移和回退

Python 3.12，锁文件复用 C04 依赖闭包，无新增服务。示例不包含凭据：

```bash
python3.12 -m venv services/integration/.local/c09-venv
services/integration/.local/c09-venv/bin/pip install --require-hashes -r services/integration/c09/requirements.lock
export PYTHONPATH=services/integration/c09:services/integration/c04:services/integration/c03:services/integration
# C03 的来源、OAuth、令牌加密、会话目录、独立数据库配置沿用 c03/config.env.example。
# 同时注入 C04_REGISTRY_FILE、C04_HOOK_KEYS_FILE（无作业时允许空注册/空 keys）。
export C09_POLICY_FILE=/run/luojia-c09/policy.json
export C09_EXECUTION_LOCK=/run/luojia-c09/controller.lock
services/integration/.local/c09-venv/bin/flask --app c09.app:create_app init-c09-db
```

`C09_POLICY_FILE` 必须为服务身份拥有、0600、无符号链接的私有 JSON。字段形状见 `policy.example.json`；自然人/角色映射应由 A/D 确认，不能照抄示例 ID。托管账号不得是普通用户或站点管理员，不向浏览器注入其令牌。`C09_EXECUTION_LOCK` 在环境或构造配置中指定同机私有目录内的唯一文件；不要按进程使用不同锁。

迁移是对独立 integration 数据库增建 `c09_*` 表和目标/预算种子行，命令可重复；C03 原有真实数据库角色检查保留，不连接或写入 Gitea 数据表。先备份 integration 数据库与 C03 加密配置/会话目录；验证失败可以停 C09、恢复匹配备份。**回滚服务代码或数据库不代表恢复 Gitea 分发**：托管中的库须按有效审批调用恢复流程并逐入口复验，不能靠重建旧库、直接写 Gitea 表或直接改回 ACL 解决。

控制面组合接口是 `Service.capture(case_id, adapter)` 和 `Service.execute(case_id, adapter)`；适配器 `GiteaCustody` 使用独立 `ManagementClient` 与受信原生入口探针。它不接受浏览器提供的执行/清理回执。完整可运行组合在 `verify_real.py` / `real_exercise.py`，固定创建并销毁自己的一次性平台、账号、OAuth 应用和密钥，直接执行真实接口，无需成员补实现。长期开启控制器、对现役库执行处置及生产发布均不在本轮授权/实测结论内。

关闭/恢复后 90 天的报告、请求键和 ACL 快照通过 `flask --app c09.app:create_app purge-c09` 清理；关闭后 180 天清理该案件整条审计。活动限制不因到期自动释放。此演示保留周期实现与 A10 按事件时间/未结案复核的候选策略差异需独立评审，不能描述为完整合规保留策略。

## 演示及验证

举报界面 `/platform/api/v1/abuse/ui`；工作人员工作台 `/platform/api/v1/abuse/ui/cases` 及案件界面 `/platform/api/v1/abuse/ui/cases/<case-id>`；原所有者申诉界面见上。所有表单用 C03 Cookie/Origin/CSRF，Jinja 自动转义，不提供上传 HTML、远程附件抓取或任意 URL。

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c09:services/integration/c04:services/integration/c03:services/integration \
  services/integration/.local/c09-venv/bin/python -m unittest discover -s services/integration/c09/tests -v
# 仅在已有项目隔离测试准入的服务器，且当前相关源码已提交时运行：
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c09:services/integration/c04:services/integration/c03:services/integration \
  services/integration/.local/c09-venv/bin/python services/integration/c09/verify_real.py \
  --allow-disposable-write --report /tmp/c09-disposable-report.json
```

真实验证用 B02 固定镜像/独立 Compose 项目、PostgreSQL 和项目 CA 验证的 HTTPS，原生 OAuth 登录，Git HTTP、嵌入式 SSH（受信导出的 host key）与 Web/raw/archive/API；还验证 C03/C04 的真实 ACL 读取路径。C04 用明确标注的合成无执行报告测 ACL，**不将其当扫描或 CI 结果**。B05 Fixture 仅供 `tests/native_probe.py` 原生转移语义实验，不修改或启动 B05 runner。所有内容均为固定无害 README，不运行库内代码。

具体命令、已测源 SHA、历史失败与最终状态以 `docs/acceptance/evidence/T-C09/` 和原三份交接为准。作者测试不等于独立评审或 Done。
