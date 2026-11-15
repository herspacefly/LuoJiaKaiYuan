# C04 持久事件、任务和报告

本服务扩展已合并C03；只做单服务器受审固定输入的持久调度，不执行仓库脚本、不运行扫描器、不签发最终ref或合并许可。依赖C01提案的身份/绑定/状态边界，但C04机器协议单独版本化，不伪装旧Schema已冻结。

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

hook钥匙文件为数组：key为至少32随机字节的hex编码、expires为服务端Unix秒、revoked为bool；current/previous固定通道钥匙由操作者明确轮换，过期或撤销即拒绝。事件服务只用read:user/read:repository专用凭据，不能共享job或管理员身份。workers注册进DB后不自动改指纹/profile；轮换与撤销需要操作者单独核对，不能由请求声明worker_id。

独立事件和worker进程使用`channel_app(user_app,'events'|'worker')`及`server(...,client_ca=...)`；事件单向TLS加HMAC，worker必须提供client_ca开启CERT_REQUIRED，绑定loopback。mTLS DER指纹直接来自已验证TLS socket，拒绝HTTP身份头、Cookie、Authorization。B前置代理不得把普通job请求转换为worker身份；worker证书仅给受信控制代理。测试/生产均不提供关闭证书验证的分支。监听器不得合并进浏览器监听或复用其before_request旁路。具体启动程序见serve.py，参数仅是配置文件路径/端口，不含密钥内容。

## 事务、恢复与清理

同一事务写幂等记录、任务和outbox；数据库唯一约束及Task.version CAS拒绝并发丢更新。PostgreSQL对worker与待领取任务加行锁/skip_locked；SQLite仅合成测试。每次用户访问、领取、输入下载、续租、结果发布都重新通过C03原grant或专用事件凭据检查Gitea当前身份/ACL/ref/commit tree；撤权/换head/换profile不放行，Gitea不可达503。

租约60秒、attempt最多300秒、任务总600秒，最多3次尝试，退避5/15秒。续租不越attempt/总截止；worker+task+attempt+fence+lease_id+服务端到期时刻须完整一致。恢复会关闭旧fence并将worker标paused；取消和恢复通知持久写入control outbox，worker通过POST /internal/v1/commands领取、POST /internal/v1/commands/<id>/ack确认收到，确认收到不等于清理通过；清理未确认/失败均停止新领取。只有操作者对外部残留核验后调用confirm_cleanup，不向worker HTTP开放“自证清理”或绑定runtime接口。attach_runtime仅供受信控制器，从已审B05上下文和实际运行回执绑定job/container/config/tool/rules/workflow及binding_digest；普通用户/worker回传不同回执409。

`recover-c04`重启及定时执行：处理过期/终态、对权威当前ref和profile摘要补漏/重扫、过期清理。恢复后的活动租约也保持原到期/fence，不能自动延长或把不明执行环境当干净。每种任务执行/覆盖/情报/策略状态单独保留；所有API明确gate_eligible=false，HTTP200不等于策略通过。D05完整情报未到位时不接受pass；D08 secret-only通过B05/D08适配器仍是partial/unknown，发现可为block。

存储上限：20000任务、10000有效幂等记录、10000事件，达到上限429而不丢历史；幂等7天，事件30天，报告24小时有效/30天保留，31天后清理终态任务及关联元数据。到期报告内容删后410，仍先查当前ACL，无权404。独立库备份/恢复沿用C03；恢复前停C04监听和控制器，保存同一checkpoint。恢复后先暂停所有worker、关闭旧租约/清除C03旧授权，执行恢复和ref对账，外部残留确认后才恢复准入。不能用切回旧代码代替数据回滚；v1仅bootstrap，不改Gitea表，不删除真实平台数据。

## 检查

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c04:services/integration/c03:services/integration services/integration/.local/c03-venv/bin/python -m unittest discover -s services/integration/c04/tests -v
PYTHONPATH=services/integration/c04:services/integration/c03:services/integration services/integration/.local/c04-venv/bin/python services/integration/c04/verify_real.py --allow-disposable-write --report /tmp/c04-real.json
```

真实驱动基于C03已审一次性Gitea/PG/Caddy夹具复制，在C04目录独立维护，不改变C03证据或脚本。只运行固定控制面请求/回执，不执行上传代码；真实HTTP/mTLS/PG/GiteaACL与控制器生成的签名push/固定结果分别标层。是否运行原生自动投递和B05/D08作业以本轮报告为准，未执行不冒充通过。长期平台配置与非作者评审仍需独立核对。
