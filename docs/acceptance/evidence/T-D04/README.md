# T-D04 CI 身份与销毁回归证据

日期：2026-11-15（Asia/Shanghai）。执行者：协助汪梦琪/JJLR7 的 D角色 AI。**当前总体 FAIL，未结项**；不能据局部通过开放用户 workflow、注入原生 Token 或声称完整 AC-ISO/AC-CI/生产安全。仅团队受审固定无害输入、单服务器共机演示。

分支 `codex/T-D04-JJLR7-ci-isolation`，基线 `ef56f016d5b703853f68bc083c337d14c36f767b`。A05/D01 开发前置已满足；B04 #18、B05 #22 已合入，未重做已交模块、未夹带未合并 D08/A06。B04被测来源 `05d7d015f3307299c56012d62d7e90a59d069310`，B05来源 `78068bc6e74f6305e04330055302fc5534b83478`；当下字节以环境摘要和真实报告为准。

## 实际检查

| 层级 | 命令/操作 | 环境及结果 |
| --- | --- | --- |
| 本地可信单元/协议替身 | `PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py' -v` | 锁定PyYAML6.0.3；[本次输出](local-tests.txt)，不代表真实服务 |
| B04/B05既有回归 | 任务私有Python+锁定PyYAML6.0.3，`unittest discover -s infra/runner/tests -p 'test_*.py' -v` | [204项PASS](baseline-runner-tests.txt)，单元/替身 |
| B补丁适用性/回归 | `git apply --check runner-fixes.patch`；临时副本应用后跑新增23项与B05既有86项 | 本地PASS，未应用到B源码/服务器；[补丁与发现](runner-findings.md) |
| 运行字节与资源 | Workbench，`collect_environment.py --report <新文件>` | [before](environment-before.json)；两个daemon/containerd分离，Runner6.0.0二进制摘要固定；平台三容器初始healthy |
| B04固定无害共机基础 | 现役 `demo.py suite --report …/b04-suite.json` | [5环境实测PASS](b04-suite.json)：四类网络、标记、CPU/内存/PID/tmpfs、取消/超时、clean/0残留；不是历史冒用 |
| B04受控组件重启 | 现役 `restart_probe.py --report …/b04-restart.json` | 专用执行组件自动回收检查已运行；当前报告待汇总；平台未重启 |
| B05完整固定作业/额外进程/故障 | D04 `real_suite.py --report …/real-results.json` | 正在汇总本轮实际结果；缺项不得放行 |
| 来源/覆盖与交接 | `check_delivery.py --report …/static-report.json` | 只检查材料完整性，不冒充实测；源FAIL、缺项、过期或漂移拒绝 |
| 独立评审 | [非作者AI技术复核](technical-review.md) | 执行前范围审查已完成；人的独立决定pending，不由作者代签 |

本地源码/配置/锁未修改 `infra/`。新增代码与使用说明见 [tests/integration/ci_isolation](../../../../tests/integration/ci_isolation/README.md)，[三份交接](../../../planning/ai-handoffs/T-D04/handoff.json)分别记录就绪层级、命令、实际提交与剩余项。

## 已确认的缺陷与身份限制

1. **原生取消联动缺口**：基线suite在调用原生取消后手动设置Event；源码与回环替身已复现，真实单通道检查正在取证。补丁删除测试辅助信号，可信控制面按精确run/SHA/event查询取消，失败关闭。
2. **精确候选排队竞态**：原suite立即读取一次queued；合成延迟反例真实失败，补丁在原有60秒预算等待精确候选，不接受重复/运行中/终态。
3. **运行时重启干扰默认桥**：本轮执行专用daemon重启后，原平台3容器仍healthy，但host docker0消失，后续默认bridge新建Gitea失败125。精确Engine29.9.3/70efc0e源码与方案见 [运行时发现](runtime-network-finding.md)。未改平台网络、未重启平台；临时测试网络绕行不能解除此缺陷，总体保持FAIL。
4. **fixture启动失败残留**：默认桥失败后，B05未保存container_id，close漏掉两个created容器。已按D04私有挂载、双标签、精确ID与created状态救援删除，补丁增加部分创建回收，不能把救援当原实现成功。

原生task Token实测：跨库404、settings403，本仓库status201/refs201；有200/201路由正控，**native_token_least_privilege=false**。原生Token只留可信控制面，job采用无凭据/断网路径。此限制不能转成最小权限PASS或用于未来Token注入。

## 场景覆盖和真实边界

SC-28：B04及B05 job四类TCP拒绝、无socket/平台卷；SC-29：新容器/标记、额外进程、资源/并发/超时/取消、重启与启动失败；SC-30：真实原生Token权限表与job无Token边界；SC-31：真实fork/临时非作者测试账号review不提权；SC-32/33：完整gate组合拒绝缓存/工件/高权触发器/浮动action和image。未开放缓存/工件功能，只验证不可准入，不伪造工件下载/解包测试。

原生run/job/log与精确SHA和workflow/payload摘要绑定；执行、清理、最终策略分别记录。secret/SAST/SCA/恶意包/AI不属于本任务运行，`trusted_luojia_ci=NOT_ISSUED`，不代替C08最终合并控制。真实实验不用未知上传内容、恶意payload、逃逸或整机破坏；范围外事项不列本轮待办。

失败首轮 [real-first.json](real-first.json) 保留：成功/故意失败完成，观察器凭据路径错误导致后续停止，已修复为从确切配置读取注册文件位置。单探针诊断在3秒观察器预算内定位导入/解析路径，改内建IP socket；没有放宽5秒job期限。系统缺ensurepip、缺任务venv内jsonschema的失败也已修复为锁定wheel+项目既有文档检查环境，不删除测试。

只导出脱敏JSON/可信本地测试输出；root私有原始日志/SQLite/测试凭据不入库。精确清理结果、剩余受阻及B/C/A下一步以最终报告和交接为准。
