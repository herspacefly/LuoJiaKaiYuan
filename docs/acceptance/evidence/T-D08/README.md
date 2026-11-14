# T-D08 本地实现与受限演示准入证据

2026-11-14（Asia/Shanghai），D角色AI协助JJLR7。基线 `9e0d0819e98bf2b8bce151d2a332c1178ab8870e`，任务分支 `codex/T-D08-JJLR7-controlled-secrets`。本轮只完成可独立开发部分，**真实扫描/平台接线及非作者评审未完成，任务非Done**。源码被验摘要见 [静态报告](static-report.json)，最终源码提交由 [handoff.json](../../../planning/ai-handoffs/T-D08/handoff.json) 关联，工作区检查不冒充已提交构建。

## 实际命令、对象与结果

环境：本地WSL、Python3.12.3、Git2.43.0；无新增Python运行依赖，文档检查复用现有jsonschema4.10.3（完整环境锁 [D03 requirements-check.lock](../../../../tests/fixtures/luojia_safe/requirements-check.lock)）。没有连接服务器、启动服务或执行仓库脚本。测试均为可信合成对象、D03固定对象数据与明确工具/进程替身。

| 命令/检查 | 类型及实际结果 | 证据 |
| --- | --- | --- |
| `PYTHONPATH=services/scanner python3 -m unittest discover -s services/scanner/tests -v` | PASS：38项，含对象范围、脱敏、缺规则/故障/超时/超限、进程协议及报告时效/来源/覆盖拒绝；无Gitleaks执行 | [service-tests.txt](service-tests.txt) |
| `python3 -m unittest discover -s tests/regression/secret_scanning -v` | PASS：3项，含50条原生形状逐字节输入通路、原标记三提交闭包与路径/hook对象拒绝；无原生规则结果 | [d03-protocol-tests.txt](d03-protocol-tests.txt) |
| `python3 services/scanner/prepare_tool.py` | PASS：ALREADY_PREPARED_NOT_EXECUTED；首次按官方校验和准备字节 | [tool-preparation.json](tool-preparation.json) |
| `gh api repos/gitleaks/gitleaks/git/ref/tags/v8.30.1 --jq .object` | tag解析为D01已记源commit `83d9cd684c87d95d656c1458ef04895a7f1cbd8e` | [profile.lock.json](../../../../services/scanner/luojia_scanner/profiles/profile.lock.json) |
| `python3 services/scanner/check.py` | PASS：profile/交接Schema/前序source记录/交付路径与文件摘要；文档静态检查 | [static-report.json](static-report.json) |
| Python AST解析本任务所有`.py`；`git diff --check`、`git diff --cached --check` | PASS：语法与空白检查；暂存范围/敏感信息人工源码审阅由作者AI完成 | [PROGRESS.md](../../../planning/ai-handoffs/T-D08/PROGRESS.md) |

## 本轮分项覆盖

| 验收项 | 已运行结论 | 仍需真实检查 |
| --- | --- | --- |
| AC-PUSH / SC-04、05、08 的D08逻辑分项 | 合成输入PASS：中间提交删除/重命名、跨ref、新branch/轻量及附注tag/直接blob-tree tag、整组违规及故障返回不可放行；忽略/allow配置不能影响对象通路 | NOT_RUN：专用扫描容器实际Gitleaks命中；正式接收薄适配与正式refs整组拒绝不能由本地报告证明 |
| AC-SCAN / SC-12、15 的secret分项 | 合成/协议替身PASS：首扫、保守增量、规则重扫、reconcile遗漏事件恢复所需范围；缺规则/摘要错/失效/缺覆盖/来源未确认拒绝 | NOT_RUN：原生七规则50样例实际正负结果，固定native历史及真实规则重扫、调度连接 |
| AC-ISO / SC-16、29 的D08静态与协议分项 | 代码/替身PASS：不checkout/执行hook/安装依赖/提取归档；路径/symlink/gitlink未支持即拒绝；固定命令/隔离环境/超时killgroup/删除临时报告 | NOT_RUN：B专用扫描profile的只读性、网络/身份/资源预算和真实销毁/无残留；B04历史探针PASS仅是前置 |

secret与SAST/SCA/恶意包/AI独立；本任务不实现后四者。0发现不表示最终工作树或完整安全基线通过。不可达且已清理历史不在扫描范围。D03原`LJ-SECRET-MARKER`只验遍历；正式七规则不含该测试规则，不能将它作为原生规则正例。

## 工具来源与准入边界

固定来源 [Gitleaks README](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/README.md)、[stdin源码](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/cmd/stdin.go)、[CLI实现](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/cmd/root.go)、[规则](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/config/gitleaks.toml)。核对`stdin/config/redact/ignore-gitleaks-allow/exit-code/report/timeout`的源码形状，但未用真实二进制运行`--help`或命令。移除所有allowlists，保留MIT通知。

发布包SHA256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`，二进制SHA256 `88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`；官方发布校验和一致，发布者签名NOT_VERIFIED。仅在被忽略的 `services/scanner/.local/tools/` 保留0400字节供后续受审镜像准备，不提交二进制。镜像digest为空，PREPARED_NOT_ACTIVATED。

## 具体接续与清理

[配置与接口方案](bc-configuration-proposal.md)已列B/C拟改文件、只读输入/最小结果通道/预算/错误与信任边界，未修改他们的目录。解除本轮真实联调阻塞需B授权并审查scanner专用profile、固定fixture与源码/镜像/规则摘要及非作者准入，之后D AI继续实现配套和实扫；无需成员补代码。C确认对象提取/任务身份/报告绑定接口，不能把JSON中的来源字段当认证。

作者完成代码后还需一名真实非作者审查此SHA及受影响安全/契约；本记录没有代签B/C或人的批准。当前不请求扩大为任意上传/生产执行，也不把范围外部署、第二后端或危险实验列为待办。

测试TemporaryDirectory已自动清理；没有写入目标Git refs、创建平台账号或运行容器，无需平台数据清理。准备的工具字节后续有用，继续保留并被Git忽略。
