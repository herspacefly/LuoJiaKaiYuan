# T-C08 可信证据与合并请求

协议 `c08-gate-v1`。本轮固定受审候选、单服务器 staging 的候选/证据台账、授权审查、事项/例外协议、一次性授权、签名写入与 Gitea 回读已完成技术审查和验证。PR #35 与 #37 的组合源码通过 305 项 staging 写控制、93 项真实 OAuth/HTTPS/启动迁移、136 项 C09 兼容检查，以及 C08/C04/C03/scanner/B08 回归；[结项与证据范围](../../../docs/acceptance/evidence/T-C08/final/review.md)。审查由 AI agent 完成，不要求负责人做人工技术评审，不冒称人工批准。

现役 Gitea 仍保持维护配置，未部署生产合并适配器。本轮原生 assignment 通路仅接纳完整 clean 报告；有限例外正反例在协议层验证，不宣称任意仓库的带发现流水线或生产全功能已上线。旧报告在[历史记录](../../../docs/acceptance/evidence/T-C08/README.md)保留原源码和范围。

## 身份、数据与状态

复用 C03 的原生 Gitea OAuth/服务端会话/实时 ACL/Origin/CSRF 和 C04 的独立 integration 数据库。浏览器不提供角色、报告、执行结果、job/container 或清理证明，也不持有合并机器人、平台管理员、模型或签名密钥。私有策略按已核实用户 ID、独立审查主体标识（`person` 字段，可用于独立 AI agent 身份）和 code/security/governance 职责授权；仓库管理员不自动成为评审者，作者及其同一审查主体的其他账号不能自批。

受信控制器 `register` 登记精确 instance/repo/PR/head/base/签名候选/tree/父关系/ref/policy/artifact/作者及风险类型；服务自动生成不可回退的 generation。切换后回到同一旧 SHA 仍产生新候选，旧审批、报告和许可不能复活；未解决事项继续携带到新候选，不能靠改提交清除。候选不是前端上传的任意对象或 URL。

secret/sast/sca/ci 四类证据分别绑定候选摘要、生产者、任务、原生 job/container、配置/工具/规则/workflow、输出摘要、执行/清理/覆盖、情报版本和时效。missing/pending/failed/cancelled/timed_out/skipped/unknown、partial/unsupported、未知清理和陈旧情报均拒绝；普通同名 status、作者 workflow 成功或模型意见不在证据入口。SCA 的两个情报摘要必须匹配当前平台策略，不能把“无依赖”当作任意 skipped 的豁免。

评审绑定该候选和策略，最多 24h；消费时重验其原 Gitea 授权、账号及当前 repo ACL，撤权后旧评审失效；至少一名非作者 code 评审，关键候选另需不同审查主体的 security 评审。未解决事项阻断；作者不能自行关闭，删评论不影响台账。有限例外必须精确 finding kind/rule/fingerprint、本候选、期限和证据摘要，governance 提出、独立 security 复核，可撤销；已确认真实密钥/恶意包不可豁免。它不能覆盖工具/身份/覆盖/清理或原子控制失败。

短期许可最多 60s，绑定候选代次/版本、证据摘要、old ref/tree/父关系；仅控制器取得随机 nonce，HTTP `merge-requests` 只返回受理状态。执行前先永久烧掉许可，再在候选事务与 Git ref 锁中重验；失败或结果未知不退款重放。跨数据库/Git 崩溃窗口会牺牲可用性，不能重置 nonce 后再试。审计为服务内追加哈希链，普通 API 不可写删；不承诺防御数据库或宿主 root。

## 当前可运行边界

- `c08.app:create_app`：浏览器 API 与 Jinja 最小界面，默认生产实例没有任何激活最终合并的适配器。即使证据齐备，也返回 `ATOMIC_PLATFORM_CONTROL_UNAVAILABLE`。
- `c08.native.dispatch` / `collect_assigned`：受信控制器以同一事务派发和登记任务，C04 工作监听器使用 C08 应用工厂校验固定 worker 和当前 PR。采集时对账 C04 的 Task、Report、Completion、Worker、实际容器清理和当前 Gitea PR。旧固定报告仍保留为独立观测。
- `GitComponentAdapter`：只供明确 `TESTING=True` 的本地固定 bare Git 组件实验。已有实测覆盖 SSH 签名、Squash 树/单父、同一 Git 事务中的 head 核验和目标更新、并发及中止清理。静态审查加入目标提交必须在 head 中、源和目标均为直接引用的检查。它**不是 Gitea 全写者适配器**，不能通过配置示例或一个布尔量把生产合并打开。
- 合成 `Observation` 仅在测试应用接受。C04 接入契约已实现，一次性联调已产出同一候选的完整实际报告，staging 全入口控制已有实测，现役部署仍按接续方案验收，见 [B、C、D 接续说明](../../../docs/contracts/c08-platform-integration-plan.md)。

## 安装、迁移与回退

Python 3.12，沿用 C04 精确依赖锁，无新增数据库或消息队列。完整真实启动在原生 Linux 服务器验证；集成进程必须能访问同一受控私网中的 PostgreSQL。Docker Desktop 的宿主进程不能默认使用容器内部 IP；本机附加 C09 尝试在数据库迁移处失败，未计入验收。不要为运行示例公开数据库端口。

```bash
python3.12 -m venv services/integration/.local/c08-venv
services/integration/.local/c08-venv/bin/pip install --require-hashes -r services/integration/c08/requirements.lock
export PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration
# 沿用 C03 配置以及 C04_REGISTRY_FILE/C04_HOOK_KEYS_FILE；不要开启 TESTING。
export C08_POLICY_FILE=/run/luojia-c08/policy.json
services/integration/.local/c08-venv/bin/flask --app c08.app:create_app init-c08-db
# 已配置上述私有配置、会话与数据库网络后，启动 API/UI：
services/integration/.local/c08-venv/bin/flask --app c08.app:create_app run --host 127.0.0.1 --port 8080
```

私有策略必须为服务身份拥有的 0600 常规文件，路径各层不允许符号链接；示意见 `policy.example.json`，摘要/自然人/角色需替换为受审实际数据，零摘要不证明来源。迁移只在独立 integration 库增建 `c08_*` 表（包括 `c08_native_assignments`），不读写 Gitea 表；可重复执行。上线前备份独立库与 C03 加密配置。回退时停用 C08 入口并恢复匹配备份，维持 B08 的原生 merge 关闭；不能恢复已烧掉许可供重放，也不能把恢复 DB 当作回滚外部 ref。已发生的引用结果应在维护状态对账，未知保持拒绝。

最小界面：`/platform/api/v1/gate/ui/<repo-id>/<pr-number>`。身份/CSRF 沿用 C03，说明和事项自动转义。所有表单和写接口携带 GET 返回的当前候选编号。发现候选变更后，重新读取并确认待操作的版本。界面展示绑定候选、缺失/失败原因和待解决事项，不把 UI 按钮或绿色状态当安全边界。`/merge-requests` 返回 202 受理不等于原生 PR 已合并。

## 复验与后续接口

应用运行时依赖仍用上面的 `requirements.lock`。下列全量测试还会导入 Runner/扫描器控制面和材料校验器，先按已有测试锁补齐独立验证环境：

```bash
services/integration/.local/c08-venv/bin/pip install --require-hashes \
 -r services/integration/c08/requirements-real.lock \
 -r services/integration/c08/requirements-check.lock
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration \
 services/integration/.local/c08-venv/bin/python -m unittest discover -s services/integration/c08/tests -v
# 提交受测代码后生成本地 Git 组件证据，报告必须是新文件：
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration \
 services/integration/.local/c08-venv/bin/python services/integration/c08/verify_component.py --report /tmp/c08-component.json
```

实际命令和源码 SHA 见本任务证据。真实 Gitea 记录回读可运行 `verify_gitea_metadata.py --allow-disposable-write --report <新路径>`，使用已缓存的锁定镜像启动一次性容器。平台接入按[联调接口](../../../docs/contracts/c08-platform-integration-plan.md)核对相同候选的端到端证据。

材料/交接 schema 检查另用 `requirements-check.lock`（Linux amd64 / Python 3.12 工具依赖），不加到运行时服务；安装后执行 `python services/integration/c08/check_delivery.py`。真实固定采集命令、初次失败与部署适配见本任务 evidence README。
