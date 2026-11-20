# T-C06：API、权限与故障回归

只运行可信合成输入或已有固定无害一次性测试栈，不接收目标 URL、长期 Token 或用户代码。没有扫描/CI 执行或模型外发。身份/报告/工单/候选的合成 fixture 仍明确为替身，原生 Gitea、TLS、OAuth、PostgreSQL 及受控 HTTPS 故障代理的结果分别记录。

Python 3.12，沿用 C08/C04 已有精确哈希锁（含所有传递依赖），不新增运行时库：

```bash
python3.12 -m venv services/integration/.local/c06-venv
services/integration/.local/c06-venv/bin/pip install --require-hashes -r services/integration/c06/requirements.lock
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=services/integration/c06/tests:services/integration/c08:services/integration/c09:services/integration/c04:services/integration/c03:services/integration
services/integration/.local/c06-venv/bin/python -m unittest discover -s services/integration/c06/tests -v
```

服务修复拒绝无法安全存储的 JSON 数字/Unicode/空字符，并归一化损坏分页 URL 的错误；网页表单同步检查文本，C09 数字字段在转换前限制长度和范围。正常 UTF-8、有限数值和字面转义文本有正控，无迁移。C09 原举报者最小受理状态有明确契约例外；完整报告/任务/候选仍须实时仓库授权，身份故障拒绝。

真实检查需先提交受测源码，再通过 Workbench 在**本次独立** `/tmp/luojia-c06-*` root Git 导出与自己的 `.venv` 执行：

```bash
.venv/bin/python services/integration/c06/verify_real.py --mode api --allow-disposable-write --report /tmp/c06-api.json
.venv/bin/python services/integration/c06/verify_real.py --mode auth --allow-disposable-write --report /tmp/c06-auth.json
.venv/bin/python services/integration/c06/verify_real.py --mode abuse --allow-disposable-write --report /tmp/c06-abuse.json
```

运行器要求整个源码工作树干净、root 私有目录、受测文件不允许其他用户写入或替换；拒绝未跟踪的控制器输入。它固定使用平台 Engine 创建独立服务栈，清除继承的 Docker/Compose 上下文，提前独占创建 0600 报告，结束后核对原容器与健康状态。三个模式串行运行，各自清理临时栈和账号。

严格 umask077 导出的可执行文件可能只有 root 可读。运行器仅把本次私有源码副本中的已审 `infra/platform/postgres-init.sh` 设为0755，使 UID1000 的数据库能读/执行其只读绑定文件；源码根目录仍0700，文件字节、Git 可执行位、现役平台及 B 配置不变。API 模式可直接第一个运行，不依赖 auth/abuse 的权限准备。

api 复用 C02 的分页、scope、专用 Token 撤销及有界代理故障；auth 复用已受审 C08 组合应用的真实 OAuth/HTTPS/迁移/审批边界；abuse 在 C09 原生限制/恢复流程前加入非法输入、CSRF、对象/身份、资源上限、网页表单与真实 PG 正向写入请求。仅删除本次临时库内该正控创建的已知报告，再继续原流程。沿用原检查，不替换目标服务或降低预期；失败记录和原始源码 SHA 保留。

当前源码与历史验收字节不同的情况，见[本轮契约](../../../docs/contracts/c06-regression-v1.md)。旧 C08/C09 的证据仍属于原 SHA；`evidence.py` 只接收五个列明文件的已审变更及当前源码的完整新证据。`check_delivery.py` 校验完整源码清单、必需检查名称、原件摘要、清理和审查记录，空列表不算通过。三份交接及原始材料位于本任务 handoff/evidence 目录。
