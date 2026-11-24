# T-D04：受限 CI 隔离回归

只验证单服务器、团队受审固定无害源码/精确提交/工作流。job 使用 B04 专用 Docker/containerd，仍无 Token、网络、宿主挂载和 socket。任务结果见 [D04 证据](../../../docs/acceptance/evidence/T-D04/README.md)；本目录不提供任意上传代码执行入口。

## 本地可信检查

从仓库根执行，CPython3.12/amd64 使用 B05 已锁定的 PyYAML6.0.3 wheel；`jsonschema` 使用项目已有文档检查环境：

```bash
python3 tests/integration/ci_isolation/prepare_local.py
PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py' -v
PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
python3 tests/integration/ci_isolation/check_delivery.py --report docs/acceptance/evidence/T-D04/static-report.json
```

`prepare_local.py` 校验现有锁定 wheel 的大小、摘要与路径后解包到被忽略的 `.local/`，不执行安装脚本或改系统 Python。替身测试不访问 Docker/Gitea；回环 HTTP 测试只连接本次创建的本机测试端口。

- `test_admission.py`：真实 protobuf 解码、TaskGate 和回环 bridge 的组合；固定仓库/SHA/actor/workflow，拒绝 fork、重放、高权触发器、浮动 action/image、cache/artifact 和额外 secret。
- `test_runner_fixes.py`：隔离临时副本直接加载**当前最终 Runner 源码**，验证取消、排队、状态回收、部分创建和严格清理。历史 `runner-fixes.patch` 不参与现役测试。
- `test_cancel_guard.py` / `test_observation.py`：当前重启证据准入、四类 IP/TCP、观察输入和宿主执行拒绝。
- `test_platform_bridge_recovery.py`：维护对象的精确归属、冲突/漂移拒绝、部分失败和回滚；不操作宿主网络。
- `test_session_receipt.py`：持有上次回执文件描述符，要求本次原子替换、私有普通文件、成功摘要及任务回执一致；预期 Runner 异常不得掩盖最终写回失败。
- `test_evidence.py`：漏覆盖、伪造绿灯、旧摘要、错误取消/重启/清理回执及缺失验收依据均拒绝。
- `test_session_receipt.py`：本次调用原子替换的独立收尾回执；旧 PASS、写入失败和预期 Runner 中断同时发生时仍拒绝。

`check_delivery.py` 是材料完整性与字节绑定审计，不执行服务，也不认证评审者身份。独立人类批准与负责人专项委托结项分别记录，专项委托不能代替失败或缺失的技术证据。

## 服务器复验顺序

先读[服务器约定](../../../docs/governance/server-access.md)，使用 Workbench。核对平台身份/健康、资源余量、源码与锁定工具、当前授权和零作业；不覆盖共享 B05 的其他任务改动。历史 D04 私有导出保留。当前复跑从干净、root 拥有且权限 0700 的 `/tmp/luojia-d04-*` Git 副本执行，直接加载该副本的 Runner；拒绝脏树或来自其他副本的模块。桥接解释器使用运行检查器的已锁定 Python 环境，报告附源码 SHA、Runner 根路径和解释器位置。

1. 运行 `collect_environment.py --report <before.json>`，记录两套 daemon/containerd、实际 cgroup、资源与逐文件摘要。
2. 在 B04 现役目录运行 `demo.py suite --report <b04-suite.json>`。
3. 运行 `restart_probe.py --report <b04-restart.json>`。它只重启专用执行组件；平台默认桥正控、完整网络快照和自动孤儿回收必须通过。
4. 将已核实摘要的官方 Runner 6.0.0 放入本次副本 `.local/gitea-runner-6.0.0`，不修改现役 Runner。用该份新证据启动完整 D04 suite：

```bash
<已按 requirements-real.lock 安装的 Python> /tmp/luojia-d04-<本次副本>/tests/integration/ci_isolation/real_suite.py --report <新的root私有目录>/real-results.json --runtime-evidence <同目录>/b04-restart.json
```

5. 采集 `<after.json>`，核对真实执行/清理、零残留、平台身份/网络保持、退出码及当前源码摘要，再导出脱敏 JSON 做材料审计。源码变化须按影响重测，不复用旧 PASS。

完整 suite 显式让临时 Gitea 使用平台默认 `bridge`；B05通用 fixture 默认仍使用任务专用桥，两条路径都有精确归属清理。默认桥缺失、重启前后网络变化或基础证明过期时，D04 必须失败，不能用临时自建网络绕过。

`job_probe.py` 仅在已有固定 sleep job 中执行：UID65532、四个 IP/TCP 连接各0.15秒、无 DNS/元数据HTTP，不读取凭据字节。受信控制器另创建固定 `sleep20`，以宿主 PID+启动 ticks 证明超时/取消后进程被回收；没有延长5秒作业预算。只运行控制器内嵌的固定探针，不运行提交代码。

## 身份、故障与维护边界

原生 Gitea task Token 留在可信控制面。status/refs 若实测201，必须保持 `native_token_least_privilege=false`；job 的有效边界来自无 Token、断网、无平台卷/socket，不能推广到未来 Token 注入配置。

原生取消只由精确 run/SHA/event 的可信状态观察触发生命周期取消；`native-cancel-only` 排除旧测试辅助信号。Runner异常退出后，仅对已证明 clean/residue=false/deny 的同一绑定作有界原生状态回收，执行、清理和原生终态分别保留。

平台缺桥恢复属于一次性明确授权维护，工具拒绝未知对象、地址冲突和非空端点；正常运行中不反复 apply/rollback。现役桥维护和升级约束见 [runtime-network.md](../../../infra/runner/runtime-network.md)。不要恢复 `bridge=none` 后重启，也不要 prune、重启平台或删除真实数据。

临时实例、容器和网络按精确 ID/名称/标签/挂载清理。root 私有原始日志、SQLite 和测试凭据不入库；保留实际失败材料与必要回执。所有输出仅是本轮固定无害演示分项，不签发 `luojia/ci`，不代替 C08、扫描/AI 或生产安全验收。
