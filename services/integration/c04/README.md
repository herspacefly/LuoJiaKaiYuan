# C04 持久事件、任务和报告

本服务扩展已合并C03；实现单服务器受审固定输入的持久调度，通过既有B04/B05/D08受信控制器运行固定作业与扫描；平台监听进程不执行仓库脚本，不签发最终ref或合并许可。依赖C01提案的身份/绑定/状态边界，但C04机器协议单独版本化，不伪装旧Schema已冻结。

## 安装与启动

Python3.12；依赖与C03精确锁闭包一致，无新增运行包。环境与独立integration数据库/角色沿用C03。所有真实值由服务用户所有的0600配置/密钥文件注入，不进命令行、仓库或日志。

```sh
python3 -m venv services/integration/.local/c04-venv
services/integration/.local/c04-venv/bin/pip install --require-hashes -r services/integration/c04/requirements.lock
export PYTHONPATH=services/integration/c04:services/integration/c03:services/integration
# 注入C03_*、C04_REGISTRY_FILE、C04_HOOK_KEYS_FILE及可选只读C04_EVENT_TOKEN。
services/integration/.local/c04-venv/bin/flask --app c04.app:create_app init-c04-db
# 用户监听沿用C03 HTTPS/Host/CSRF，长期部署由B复核后配置。
services/integration/.local/c04-venv/bin/gunicorn --bind 127.0.0.1:8093 --certfile /etc/luojia-c03/tls.crt --keyfile /etc/luojia-c03/tls.key --access-logfile /dev/null 'c04.app:create_app()'
services/integration/.local/c04-venv/bin/flask --app c04.app:create_app recover-c04
```

registry为受信操作者私有JSON，字段：instance_id；repositories（数值ID字符串→branch、精确approved_commits）；profiles（kind、config_digest/tool_digest/rules_digest/workflow_digest/input_digest，均64位SHA256、可选精确input_file、full_intelligence_verified=false）；hook（id、repository_id、profile、kind）；workers（id、DER证书fingerprint、profiles）。输入文件应在操作者私有目录，0600、无软链、≤2MiB，内容sha匹配input_digest；不接受用户路径/URL/命令/镜像。profile变更改变policy_digest，旧输入或旧规则的任务不能被复用为当前结论。

私有注入模板（占位符必须由B的受信控制面替换，禁止直接启动或放到浏览器/job环境）：

```text
C04_REGISTRY_FILE=/etc/luojia-c04/registry.json
C04_HOOK_KEYS_FILE=/etc/luojia-c04/hook-keys.json
C04_EVENT_TOKEN=<dedicated-read-user-read-repository-token>
# C03_DATABASE_URL / C03_TOKEN_KEY / C03_SECRET_KEY / OAuth与CA配置沿用C03，独立集成库。
# 文件由服务用户所有；目录0700、文件0600；worker证书只交控制代理。
```

```json
{
  "instance_id": "<fixed-instance-id>",
  "repositories": {"<numeric-repository-id>": {"branch": "main", "approved_commits": ["<reviewed-40-hex-sha>"]}},
  "profiles": {"platform-default": {
    "kind": "secret", "input_file": "/var/lib/luojia-c04/private/approved-input.bin",
    "input_digest": "<sha256>", "config_digest": "<sha256>", "tool_digest": "<sha256>",
    "rules_digest": "<sha256>", "workflow_digest": "<sha256>", "full_intelligence_verified": false
  }},
  "hook": {"id": "<fixed-hook-id>", "repository_id": 0, "profile": "platform-default", "kind": "secret"},
  "workers": [{"id": "<controller-id>", "fingerprint": "<client-certificate-DER-sha256>", "profiles": ["platform-default"]}]
}
```

hook-keys.json形状为`[{"key":"<at-least-64-hex-random-key>","expires":0,"revoked":false}]`；expires必须由操作者设置为明确有效期。上面0和尖括号均故意不可用，不能以测试默认值替换真实配置。B05/D08适配额外要求profile中b05_binding_digest（B05原生规范JSON全binding摘要）、d08_binding_digest/d08_profile_digest/d08_snapshot_digest；ci.task_id必须对应已登记的actions-<id>，B04实际inspect与环境/容器映射由受信控制器先验核对，不接受job自报。

Gitea原生hook以所配置secret的UTF-8字节作HMAC钥匙；hook-keys.json的key则编码为这些字节的hex。例如生成一次性ASCII secret后，Gitea填secret原文，C04填`secret.encode("utf-8").hex()`，不能把两侧文本直接照抄。原生自动投递实测使用独立fixture网桥地址与临时CA，Gitea保持TLS验证及精确host allowlist，没有手工构造请求替代投递。

hook钥匙文件为数组：key为至少32随机字节的hex编码、expires为服务端Unix秒、revoked为bool；current/previous固定通道钥匙由操作者明确轮换，过期或撤销即拒绝。事件服务只用read:user/read:repository专用凭据，不能共享job或管理员身份。workers注册进DB后不自动改指纹/profile；轮换与撤销需要操作者单独核对，不能由请求声明worker_id。

独立事件和worker进程使用`channel_app(user_app,'events'|'worker')`及`server(...,client_ca=...)`；事件单向TLS加HMAC，worker必须提供client_ca开启CERT_REQUIRED，绑定loopback。mTLS DER指纹直接来自已验证TLS socket，拒绝HTTP身份头、Cookie、Authorization。B前置代理不得把普通job请求转换为worker身份；worker证书仅给受信控制代理。测试/生产均不提供关闭证书验证的分支。监听器不得合并进浏览器监听或复用其before_request旁路。具体启动程序见serve.py，参数仅是配置文件路径/端口，不含密钥内容。

## 事务、恢复与清理

同一事务写幂等记录、任务和outbox；数据库唯一约束及Task.version CAS拒绝并发丢更新。PostgreSQL对worker与待领取任务加行锁/skip_locked；SQLite仅合成测试。每次用户访问、领取、输入下载、续租、结果发布都重新通过C03原grant或专用事件凭据检查Gitea当前身份/ACL/ref/commit tree；用户任务还必须保持仓库push写权限，降为只读即拒绝；事件身份仅需专用只读权限。撤权/换head/换profile不放行，Gitea不可达503。

租约60秒、attempt最多300秒、任务总600秒，最多3次尝试，退避5/15秒。续租不越attempt/总截止；worker+task+attempt+fence+lease_id+服务端到期时刻须完整一致。恢复会关闭旧fence并将worker标paused；取消和恢复通知持久写入control outbox，worker通过POST /internal/v1/commands领取、POST /internal/v1/commands/<id>/ack确认收到，确认收到不等于清理通过；清理未确认/失败均停止新领取。完成报告先由受信控制面调用attach_completion封存当前lease和精确report摘要；worker HTTP结果必须与封存摘要相同，缺失503、篡改409。只有操作者对外部残留核验后调用confirm_cleanup，不向worker HTTP开放“自证清理”或绑定runtime接口。attach_runtime仅供受信控制器，从已审B05上下文和实际运行回执绑定job/container/config/tool/rules/workflow及binding_digest；普通用户/worker回传不同回执409。

`recover-c04`重启及定时执行：处理过期/终态、对权威当前ref和profile摘要补漏/重扫、过期清理。恢复后的活动租约也保持原到期/fence，不能自动延长或把不明执行环境当干净。每种任务执行/覆盖/情报/策略状态单独保留；所有API明确gate_eligible=false，HTTP200不等于策略通过。D05完整情报未到位时不接受pass；D08 secret-only通过B05/D08适配器仍是partial/unknown，发现可为block。

存储上限：20000任务、10000有效幂等记录、10000事件，达到上限429而不丢历史；幂等7天，事件30天，报告24小时有效/30天保留，31天后清理终态任务及关联元数据。到期报告内容删后410，仍先查当前ACL，无权404。独立库备份/恢复沿用C03；恢复前停C04监听和控制器，保存同一checkpoint。恢复后先暂停所有worker、关闭旧租约/清除C03旧授权，执行恢复和ref对账，外部残留确认后才恢复准入。不能用切回旧代码代替数据回滚；v1仅bootstrap，不改Gitea表，不删除真实平台数据。

## B05/D08控制器接线和兼容迁移

`c04.controller.RuntimeProof`只在受信控制器内使用：原B04/B05 `_ready`或D08 `_ready_scan`通过后，bind再次读取专用daemon的实际inspect、核对owner/environment/job/container与隔离配置并调用attach_runtime。原`_destroy`完成后，destroyed对daemon残留再核验；清理失败锁定在该attempt，后续回收不会把失败洗成成功。普通job没有控制器证书、DB或daemon socket。

B05使用`from_b05(task, receipt, native_ci_report, proof)`，核对原生RPC gate绑定、实际task/job、environment、工具锁和workflow摘要。D08使用`from_d08(task, receipt, native_outcome, proof, now)`，核对经D08原控制器验证的封装、packet/报告摘要、profile/snapshot/updates、roots/覆盖对象与时效。两者分别生成报告并封存完成摘要，然后由mTLS通道提交；旧`from_b05_d08`组合入口返回CONTROL_PLANE_PROOF_REQUIRED，不允许共享两种容器的清理证明。长作业必须在租约内通过renew取得新lease并更新受信proof；本轮固定短作业未采用超时后补签或延长截止。

D05 使用 `luojia_scanner.supply.c04.from_d05` 接入私有 C08 assignment。负责人于 2026-11-18 批准的 profile 与官方双情报、完整覆盖、实际控制面执行及清理证明齐备后，SAST/SCA 可分别生成 complete/pass 报告，使用同一 worker mTLS 通道持久化并交由 C08 核验。一次性真实 PostgreSQL/Gitea 联调的四份报告和摘要见 [C04 当前 C08 接入记录](../../../docs/acceptance/evidence/T-C04/c08-approved-profile.json)。这不改变普通 C04 HTTP 报告的独立证据等级。

此次新增`c04_control_completions`表，无Gitea表变更、无既有列改写。升级时停止监听/控制器、备份独立集成库与C03密钥/配置，运行init-c04-db两次核对幂等，再恢复监听；旧队列记录保留，新报告必须取得完成摘要。迁移测试从缺少该表的已有队列启动，检查任务仍存在且新表建立。回滚必须恢复同一数据库checkpoint与匹配源码；已有证据、审批适用性和活动租约不能沿用。恢复后先暂停worker并关闭旧租约、清除旧完成证明及C03授权，执行ref对账和实际外部残留核验，确认后才恢复领取。

真实D08对接导入审查过的固定packet所含Git对象，逐一重算OID，通过Gitea CreateBranch API注册指向精确根提交的分支，再由C04只读客户端取得权威head/tree。D08原packet的固定namespace保持原样，C04私有profile显式绑定其digest/roots到本次临时repo；不会声称D08原报告使用了新repo的身份。范围仅这两个受审样例，不开放任意快照。

## 检查

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c04:services/integration/c03:services/integration services/integration/.local/c03-venv/bin/python -m unittest discover -s services/integration/c04/tests -v
PYTHONPATH=services/integration/c04:services/integration/c03:services/integration services/integration/.local/c04-venv/bin/python services/integration/c04/verify_real.py --allow-disposable-write --report /tmp/c04-real.json
```

B05/D08一次性桥接（仅root，源码checkout须在`/tmp/luojia-c04-workers-*`；项目现有专用测试daemon、已审B05 Runner与D08激活材料必须存在）：

```sh
python -m pip install --require-hashes -r services/integration/c04/requirements.lock -r infra/runner/requirements-actions.lock
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c04:services/integration/c03:services/integration python services/integration/c04/verify_workers.py --allow-disposable-write --report /tmp/c04-workers.json
python services/integration/c04/check_delivery.py --report docs/acceptance/evidence/T-C04/real-integration.json --workers docs/acceptance/evidence/T-C04/real-workers.json --self-test
```

PyYAML仅供B05受信控制器解析固定workflow，精确锁沿用其requirements-actions.lock，无新增job/生产服务运行依赖。驱动自建Gitea、PostgreSQL、账号和只读PAT，继承B02精确bootstrap最小数据库角色；不接受长期实例地址、真实用户或长期令牌。B05执行五条路径，D08执行两条正负例；控制面独立采集容器ID与完成摘要，mTLS回写并测试篡改/旧fence拒绝与幂等。失败时也按精确归属清理；仅本任务的孤儿允许恢复，其他任务残留会拒绝执行。D08沿用实测激活源码/镜像，具体SHA与当前C04源码分别记录，未重写原激活文件或批准。

真实协议驱动基于C03已审一次性Gitea/PG/Caddy夹具复制，在C04目录独立维护，不改变C03证据或脚本。只运行固定控制面请求/回执，不执行上传代码；真实HTTP/mTLS/PG/GiteaACL与控制器生成的签名push/固定结果分别标层。两套真实脚本必须串行运行，并等待上一套临时资源清理结束；否则后启动套件会把前一套临时容器当作需保持运行的基线，导致保留检查失败。两套报告分别记录协议夹具与实际作业，联合检查器核对同一源码；最终状态以当前证据为准。长期平台配置不在本轮部署范围，独立评审单列。
