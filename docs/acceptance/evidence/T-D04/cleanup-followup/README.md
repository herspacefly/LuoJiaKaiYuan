# D04 退出清理后续修复

以下保留 PR #27 当时的本地范围与 NOT_RUN。此后对当前源码的真实复验另见[当前证据](../README.md)，不改写旧结果。

2026-11-16，直接审查PR #26合入的`actions_suite.py`后发现：finally中的步骤串行裸执行，任何收尾错误会跳过后续撤销/关闭并掩盖原始作业错误；poll与killpg之间的进程退出也会触发同一问题。本次沿用负责人对D04必要修复、任务PR和自主合并的授权。

功能修复：

- `terminate_runner`只捕获进程已退出的`ProcessLookupError`，仍执行有界wait；其他权限/超时错误保留为清理失败。
- 关闭准入、终止Runner、取消、排空、回收、身份撤销、服务关闭和回执保存分别尝试；失败不终止其他独立收尾步骤。排空失败时不并发启动容器/原生状态恢复，避免与仍运行的handler竞态。
- 原执行结果和容器清理事实保持，额外写`session_cleanup`及`session-cleanup.json`。任何收尾失败都阻止正常返回；有原始异常时保留原始异常，否则抛固定清理失败异常。
- 错误只保存固定阶段名和异常类，不保存可能包含凭据的上游异常文本。落盘失败同样阻止成功，不能保证在磁盘故障时仍能写出回执。

验证直接执行真实finally代码，并替换明确的控制面/进程依赖，覆盖各步骤失败、多处同时失败、原异常保留以及TERM/KILL退出竞态。这些是针对功能缺陷的单元/协议替身验证，不是服务器故障注入。

实际命令：

```bash
python3 tests/integration/ci_isolation/prepare_local.py
PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s infra/runner/tests -p 'test_*.py'
PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py'
```

[修复前回归失败](before-fix.txt)保留；[283项Runner检查](runner-tests.txt)和[101项D04检查](isolation-tests.txt)均通过，PyYAML6.0.3沿用现有摘要锁。没有运行服务器真实回归或部署新版；主证据目录的真实PASS仅适用于原先封存源码，不可用于这次修改后的源码。原实测报告、原source-manifest和交接不改写为新版已验证。需要使用新版服务器结果时，须先部署并重新采集相关真实证据。
