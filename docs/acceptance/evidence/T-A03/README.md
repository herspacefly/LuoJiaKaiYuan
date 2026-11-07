# T-A03 W1 候选基线与静态证据

设计日期2026-11-07，结项及知识整理日期2026-11-08，Asia/Shanghai；a03-baseline-v0.1-draft。作者为 A 角色 AI，协助张宇翔/herspacefly。只做 W1 文档、Schema/示例和静态检查；未安装运行依赖、启服务、运行容器/扫描/CI或调用模型。负责人已明确接受本轮W1结项并授权合并，状态Done；正式领域采用/接口/部署锁与真实运行另验。

## 交付与边界

| 入口 | 用途 |
| --- | --- |
| [ADR-0001](../../../decisions/0001-platform-baseline.md) | 推荐/备选、精确候选/许可/安全约束、资源成本、GAP-01–06、DEC-01–06与失败停止条件 |
| [milestones](../../../planning/milestones.md)、[backlog](../../../planning/backlog.md) | 37任务/50人日复算，暂缓P1余46.5；W1退出逾期及容量未知，不执行A05或改任务依赖 |
| [baseline.schema.json](baseline.schema.json)、[baseline.example.json](baseline.example.json) | 只约束提议数据，非部署锁、生产策略或批准记录；摘要均null，AI禁用/批准预算0 |
| [reconciliation.json](reconciliation.json) | C/D/B原始差异、具体目标文件、推荐和解除条件 |
| [coordination.patch](coordination.patch) | C契约README和D评审稿的可应用协调文本，**未应用**；不改变正式Schema或代签冻结；后续维护者AI在获授权任务中同步契约/消费者/示例与检查 |
| [experiments.json](experiments.json) | 8组受控实验设计，关联原B01实验/验收和任务；成功/故意失败/越权均有判据，实际全部NOT_RUN |
| [dependency-facts.json](dependency-facts.json) | GitHub只读元数据/评审快照，PR #5/#6/#7真实已合入；原始交接SHA与Squash合入SHA区分 |
| [sources.json](sources.json)、[collect_sources.py](collect_sources.py) | 23项官方公开来源的本轮HTTP/hash/精确包元数据；只取元数据，不运行下载物。PyPI空漏洞列表不证明无漏洞 |
| [verify_dependencies.py](verify_dependencies.py)、[dependency-static-report.json](dependency-static-report.json) | 审读已跟踪静态脚本后，以runpy加载定义、调用其静态函数/合成反例；不进入其报告写入main，不改B/C/D证据。C01的5个HMAC向量仅合成协议向量，非HTTP验收 |
| [check_static.py](check_static.py)、[static-report.json](static-report.json) | 本任务Schema/输入对齐、依赖祖先/交接、任务图/工时/P0保留、链接/补丁及反例检查；含输入hash，失败退出非零 |
| [initial-check-failure.json](initial-check-failure.json) | 首次过早运行依赖检查时T-A03交接链接目标尚未生成的失败。补齐产物后复验，不删链接/跳检查 |
| [review.md](review.md) | 原技术复查及基础隔离顺序修复的历史记录；最终38个拒绝反例见static-report.json，不是独立领域批准 |
| [closeout.md](closeout.md) | 当前合并/清理事实、六面知识收尾与复核命令；不将原报告快照当作运行验收 |
| [PROGRESS](../../../planning/ai-handoffs/T-A03/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-A03/BLOCKED.md)、[handoff](../../../planning/ai-handoffs/T-A03/handoff.json) | 真实命令/结果、SHA/PR模式、待决/分层状态、下一角色输入 |

## 实际检查入口

从仓库根执行；使用已有Python/jsonschema，不安装依赖：

```sh
python3 docs/acceptance/evidence/T-A03/collect_sources.py
python3 docs/acceptance/evidence/T-A03/verify_dependencies.py
python3 docs/acceptance/evidence/T-A03/check_static.py --self-test --report docs/acceptance/evidence/T-A03/static-report.json
git apply --check docs/acceptance/evidence/T-A03/coordination.patch
git diff --check
# 仅暂存本任务白名单并审阅后：
git diff --cached --check
```

collect_sources只读取硬编码官方公开URL，保存元数据/响应hash，无法取得返回非零并保留旧尝试；不提供私有源码或凭据。check_static离线检查，不递归联网解析Schema。依赖复查只针对已审读的设计检查器，样例内容作为数据，不执行仓库上传代码；B/D原始main固定写自身目录，因此调用静态函数将结果保留在本目录，不修改他人产物。

来源抓取23/23成功，代表可取得，非安全/兼容通过；精确镜像/二进制、SBOM/传递依赖锁、签名/规则和生产情报均待后续真实任务。文档引用的B/C/D历史PASS与本轮复查分别存放；本次实际结果以报告及PROGRESS为准，不沿用旧绿勾。

## 下一角色与最终确认

负责人审DEC-01/02/03，B/C/D按明确产物SHA评审候选和GAP；成员可直接给意见，AI负责修复。C接续协调补丁并维护唯一契约；A05另做可投入容量/评审返工去重及日期签署。DEC-06的供应商/模型凭据未知只影响P1。本次用户接受W1交付并豁免本任务独立评审完成条件，acceptance_ready=true仅指文档；领域具体决定仍pending，本轮无真实接口，integration_ready=false。A03确认不等于A05/B04/C07或整个P0通过。
