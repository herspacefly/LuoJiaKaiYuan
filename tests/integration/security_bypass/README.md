# T-D09 固定无害组合回归

仅用于本轮单服务器受限演示。用例索引在 `tests/fixtures/security_bypass/cases.json`；本任务结果、源码绑定和阻塞见 `docs/acceptance/evidence/T-D09/README.md`，不继承其他任务的 PASS。

本地回归连接 C03/C04/C08/C09 的真实逻辑与显式合成身份、报告和 daemon。D09-14/31 使用新建临时 README Git 库，后者用两个线程同时争用同一 old ref；其他作业不执行。RPC/bridge 测试只用回环 HTTP 和控制器替身，不联系公网。源码、workflow、规则和特殊字段作为受审数据，不导入或运行测试仓库内容。

控制面检查依赖复用 C08 的两个哈希锁，安装在独立 venv；不改共享依赖、不在输入仓库运行安装脚本：

```bash
python3 -m venv .local/d09-venv
.local/d09-venv/bin/python -m pip install --only-binary=:all: --require-hashes \
 -r services/integration/c08/requirements-real.lock -r services/integration/c08/requirements-check.lock
.local/d09-venv/bin/python tests/integration/security_bypass/run_local.py --report /tmp/d09-local-new.json
.local/d09-venv/bin/python tests/integration/security_bypass/reproduce_identity.py --report /tmp/d09-identity-new.json
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c08:services/integration/c04:services/integration/c03:services/integration \
 .local/d09-venv/bin/python -m unittest discover -s services/integration/c08/tests -v
```

若本机 Python 缺 ensurepip，可由已有可信 venv 的 pip 用 `--python .local/d09-venv/bin/python` 安装上述原锁；不要换成未锁定版本。报告参数须为新路径。复现器修复前返回 FAIL/许可已签发，修复后必须返回 PASS/`RUNTIME_IDENTITY_REUSED`/未签发许可；它不执行容器作业。

真实入口 `run_real.py` 不接受目标 URL 或已有凭据，只调用已审 C08/C09 的一次性实例工具。先读服务器访问约定和本任务交接，通过 Workbench 在明确的团队测试实例上从干净提交导出到 root 私有的 `/tmp/luojia-c08-native-*`。输出置于源码外；不得直接在现役平台目录执行。各套件串行运行，有其他验证进程或清理失败时停止动态工作。

```bash
# 在已授权服务器的干净私有导出内，PYTHON 为按上述锁安装的独立检查解释器
"$PYTHON" tests/integration/security_bypass/run_real.py --allow-disposable-write \
 --suite moderation --report /tmp/d09-moderation-new.json
"$PYTHON" tests/integration/security_bypass/run_real.py --allow-disposable-write \
 --suite gate-confirmed --official /tmp/registered-official --official-pins /tmp/registered-pins.json \
 --report /tmp/d09-confirmed-new.json
# 另一干净导出，参数相同但 suite=gate-unknown，验证未知/不完整检查在写入前被拒、正式ref/PR不变、许可销毁且不可重放
```

gate 套件在作业开始前要求专用执行盘至少256MiB可用，沿用既有回放保护；不足时不启动作业、不删除共享镜像或降低阈值。官方情报必须是交接已登记且未过期的精确投影，不刷新时间伪装新鲜；不得在测试中查询私有包或任意外网地址。moderation 不使用专用执行盘，可独立检查真实 OAuth/ACL/限制/恢复；其中报告内容是合成数据，不能算真实扫描。

`verify_unknown_guards.py`（2项）和`verify_unknown_semantics.py`（3项）分别用真实临时Git/合成身份验证更新前未知或缺失检查拒绝、nonce销毁/重放、条件恢复不复活许可，以及场景接线不会调用旧的“先写Git后元数据未知”故障。两份脚本由独立检查解释器直接运行，属于本地测试，不代替真实gate。`run_postgres.py --allow-disposable-write --report <新路径>`只在指定服务器的干净root私有导出中执行，测试3项真实PostgreSQL组件（身份/执行器/报告仍为替身）；`verify_postgres_guards.py`提供4项本地守卫检查。

最终 ref、PR、ACL、执行与清理分别记录。实际套件或独立评审未齐备时保留 Draft，不能标 Done 或全安全通过。没有新增生产 API、数据库迁移或部署操作。
