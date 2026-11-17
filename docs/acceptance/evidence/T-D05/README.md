# T-D05 本轮交付与证据

2026-11-17，本轮**固定受审无害单服务器演示完成**。原 [PR #30](https://github.com/herspacefly/LuoJiaKaiYuan/pull/30) 经源码审查、恢复未推成果、修复及真实复验；[发现/处理/授权](review.md)、[操作与覆盖](../../../../services/scanner/SUPPLY.md)、[三层交接](../../../planning/ai-handoffs/T-D05/handoff.json)。受验实现为 `f4ea0921a3b23bee82ef4378e9dff4ea37e2bc4d`，后续交付提交只更新文档/证据。

| 证据层级 | 本次结果 | 原始记录 |
| --- | --- | --- |
| 服务内与明确工具/Docker/证明替身 | 121 tests，OK；包括新增先红后绿缺陷回归及28个固定案例的接收协议一致性 | [完整测试日志](unit-tests.txt) |
| D08 协议回归 | 3 tests，OK，含50个原生密钥形状的逐项传输校验；未在本命令运行Gitleaks | [日志](d08-regression.txt) |
| D03 样例/静态检查回归 | 31 tests，OK | [日志](fixture-profile-regression.txt) |
| 真实 B04 限制下的 Semgrep/依赖处理 | 28个固定案例全部符合预期：15 SAST、12 SCA、1路径；正常/风险/unsupported拒绝各按预期检查；扫描残留0、平台前后相同 | [真实逐例报告](runtime-suite.json)、[镜像准备](runtime-preparation.json)、[完整固定清单](runtime-manifest.json) |
| 真实 C04 集成 | 一次性 Gitea/PostgreSQL/OAuth/HTTPS/mTLS，72项检查PASS；扫描任务、独立daemon观测、结果持久化、伪造/错误fence拒绝、跨用户/撤权ACL；清理PASS、原容器保留 | [真实报告](c04-native.json) |
| 官方元数据更新与精确匹配 | 4个获准公开坐标；minimist 0.0.8命中高危漏洞，flatmap-stream 0.1.1命中独立恶意包；minimist 1.2.8及packaging 25.0无对应发现；48h到期拒绝 | [匹配结果](official/match.json)、[完整HTTP/原记录/许可回执](official/provenance.json)、[漏洞投影](official/vulnerability.json)、[恶意包投影](official/malicious_package.json) |

实际受限镜像ID、配置与源码绑定见 [activation](runtime-activation.json)。`runtime-admission-self-check.json` 仅用于固定实验的作者技术准入，不伪装成独立领域评审；本次完整审查、修复及负责人专项委托另见 review.md。历史OOM、初次锁拒绝、旧控制器重算路径与回归失败保存在 `history/` 和 `runtime-oom-256m.json`，不覆盖为PASS。

## 可复现命令

本次本地工具环境是 `/tmp/luojia-d05-review-venv`（仅安装扫描服务归一化/Schema测试库，没有安装Semgrep或输入仓库依赖）。该临时环境收尾后可按SUPPLY重新创建：

```sh
PYTHONPATH=services/scanner /tmp/luojia-d05-review-venv/bin/python -m unittest discover -s services/scanner/tests -v
/tmp/luojia-d05-review-venv/bin/python -m unittest discover -s tests/regression/secret_scanning -v
/tmp/luojia-d05-review-venv/bin/python -m unittest discover -s tests/fixtures/luojia_safe -v
/tmp/luojia-d05-review-venv/bin/python services/scanner/check_supply.py --report /tmp/d05-static.json
git diff --check
git diff --cached --check
```

服务器经Workbench进入 `/opt/luojia/d05-f4ea092`，使用其 `.local/controller-venv/bin/python` 执行 `services/scanner/demo/run.py prepare|suite --report <新报告路径>`；C04使用 `.local/c04-venv/bin/python tests/integration/supply_scanning/verify_c04.py --d05-root /opt/luojia/d05-f4ea092 --allow-disposable-write --report <新报告路径>`。均设置 `PYTHONPATH=services/scanner:services/integration/c03:services/integration/c04:services/integration`。实际顺序及退出码见 [run-state](runtime-run-state.json)。准备/套件只能在共享执行池空闲时串行调用，固定源码/profile/context/镜像漂移拒绝；不要绕过全局锁。

官方情报命令见SUPPLY；本次WSL直连OSV失败后显式采用 `--use-operator-proxy`，仍保持固定HTTPS目的地、证书验证和无重定向。该元数据检查不解析真实项目锁文件，不下载、安装或执行这些公开包；D03作业里的漏洞/恶意包数据仍是标注的合成情报。两份证据不能互相冒充。

## 覆盖和下一角色

SC-10/11：服务内精确来源/版本/依赖关系和真实D03正反例，另有上述独立官方数据实证。SC-13：真实七规则及不支持语言。SC-14：base/head/candidate新增/保留/移除、情报更新重算及候选风险保留是服务内测试；不冒称已经执行C08正式合并。SC-15：缺源/过期/伪报告与绑定拒绝的服务内回归，另有真实C04伪作业/错误fence拒绝。SC-16：固定路径/模式/ignore/hook数据拒绝及容器动态只读/网络/敏感路径观测。SC-12的全历史secret属D08，实际refs对账/调度按C04契约，不由本任务新建队列。

最终D05部署保留于 `/opt/luojia/d05-f4ea092` 供复跑和C后续对接；共享B04运行时、平台、数据及凭据保留。无新数据库迁移、无B/C模块配置改动或公开扫描端点。glibc/musl工具依赖各68个wheel锁定来源见 [glibc](tool-wheels.json)、[musl](tool-wheels-musl.json)，C04依赖来源见 [清单](c04-tool-wheels.json)；前置实际SHA见 [dependencies](dependencies.json)及[现场合并核验](dependency-merges.json)。

本轮报告保持 `NOT_A_PERMIT`，secret需独立D08结果，C04仍 `gate_eligible=false`。C接续C08前须核对C07完整NO_GO及其余前置，登记当前输入/策略/profile/双情报pin并复核worker、lease/fence和真实销毁证明；不能把此PR合并当成正式门禁已上线。任意上传、生产、全语言/全生态、商业模型和人类B/C具名签署均未在本次验收，不列作已完成事项。
