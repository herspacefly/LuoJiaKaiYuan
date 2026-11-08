# T-B04 实际证据

当前：本地配置/受控替身检查已运行；真实独立节点尚未提供，VM/网络/资源/销毁动态检查全部 **NOT_RUN**，D 复核 pending。T-B04 未 Done，不放行 CI/扫描。

| 文件 | 用途与真实边界 |
| --- | --- |
| [local-checks.json](local-checks.json) | 精确 argv、退出码、stdout/stderr、代码 hash；包含预期退出 2 的本地执行门禁拒绝，不能当网络隔离动态输出 |
| [collect_checks.py](collect_checks.py) | 可复跑本地静态、单元/协议替身和门禁拒绝；不运行 guest 负载或任何 VM |
| [source-checks.json](source-checks.json) | 本轮官方公开资料 HTTP/内容摘要及镜像元数据来源；不证明签名、安装物或兼容通过 |
| [review-plan.md](review-plan.md) | D 的配置/探针预审、动态复核及后续 D 测试方案；pending，未改他人目录 |
| [dependencies.json](dependencies.json) | 本轮 Git 基线、A05 和远端 B02 Draft 来源/未满足范围 |
| [document-checks.json](document-checks.json) | 使用环境已有 jsonschema 4.10.3 验证 handoff，另核对链接、产物和本地证据代码 hash；未安装新依赖 |

本地复跑：`python3 docs/acceptance/evidence/T-B04/collect_checks.py`。检查器输出 `result=PASS` 只描述这些本地检查；`dynamic.result=NOT_RUN` 和 review pending 独立保留。宿主运行依赖通过目标节点的 `packages` + `host-packages.lock` 另锁，本轮本地检查仅用 Python 标准库与已有 systemd-analyze，没有安装或启动虚拟化服务。

真实动态命令是独立节点上的 `sudo python3 /opt/luojia-b04/verify.py --report /var/lib/luojia-b04/dynamic-report.json`，前置安装/gate/prepare/评审详见 [部署说明](../../../../infra/runner/README.md)。本轮没有这个动态报告，不能预填 PASS。未来报告先脱敏并核对机器/版本/时间/InvocationID，再纳入证据；字段格式不代替真实性与独立复核。
