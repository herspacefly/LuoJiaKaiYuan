# T-D08 知识收尾

日期：2026-11-14（Asia/Shanghai）。本次neat-freak仅同步D08及受影响项目入口，不扩展为全部项目审计，不改B05并行实现、运行配置、安全策略或生成记忆。

## 现役答案

- 实现/接口：[扫描服务](../../../../services/scanner/README.md)。真实工具与测试替身、打包与运行：[运行手册](../../../../infra/scanner/README.md)。
- PR #21已合并，提交`83ee87a96cd8fd9efdddcfee43f690e5c6212e70`；源码修复`31d691f`、被审PR head `d2510e3`及精确分支清理见[publication.json](publication.json)。
- 部署仍是`/opt/luojia/d08-18051ca`、运行源码`18051ca5d9d92ff7c1575f6db294951c025167d7`、镜像`sha256:a9816b61fbfcb3176e9c0fd8e2085b4d9f01698c30e28d1b8677eefce272b5ae`。新合入的打包修复没有被冒称重新部署；实际执行相关14个文件逐字节一致的比较见[审查](review.md)。未来重建需封存新源码并重新激活。
- 本轮范围是固定D03无害单服务器演示。七规则密钥历史扫描已经实测；正式推送/最终ref/合并许可仍由B08/C08另验，SAST/SCA/恶意包/AI及生产/任意上传均未据此通过。

## 六面审计

| 事实面 | 状态 | 核验与处置 |
| --- | --- | --- |
| 代码 | verified-current | 核对合入源码、Dockerfile COPY真实Gitleaks、真实打包摘要校验及测试替身边界；本次未改代码。 |
| 运行态 | verified-current | 本次Workbench只读核对activation、物理源码/输入包绑定和镜像preflight，封存工具字节匹配工具锁；执行池作业0、paused=false，平台三个服务健康，ID/镜像与review实测相同。 |
| 文档 | changed-and-verified | 修正根入口/索引、D08任务状态/AI入口、infra摘要与架构旧W1表述；运行手册集中解释真实工具随镜像交付，测试替身不用于部署；验证命令见下。 |
| 规则 | verified-current | 仓库现行AGENTS.md、workflow及目录归属已核对；无子目录规则或仓库规则软链，用户级Codex AGENTS为空。D08授权例外留在任务证据，不改写为项目通用权限。 |
| 记忆 | out-of-scope | generated-read-only：只读历史索引用于定位经验，不直接修改MEMORY或rollout，不新增长期记忆。历史D03未实扫不覆盖当前D08实测。 |
| 工作区 | pending | 原D08审查分支/临时工作区已在前一轮清理；本次新增独立文档worktree保留供复核，B05主工作区继续保留，不将其判作垃圾。 |

## 差异与验证

权威实现和[已发布交接](../../../planning/ai-handoffs/T-D08/handoff.json)已经是Done，backlog/AI入口却仍为Planned或漏计D08；现已同步。docs索引与目录设计仍称只有W1文档或没有应用，infra摘要仍称扫描只有契约；按当前源码与真实运行证据就地更正。初始化目录树明确标为历史设计，不再冒充当前文件清单。原D01设计/原失败证据和作者自查保留，不把历史记录改成新测试。

本次执行`audit-inventory.sh`机械盘点全部Markdown（修改前159篇），并枚举全部受版本管理文件；审阅规则、入口、架构、任务索引及D08相关说明。执行`python3 docs/acceptance/evidence/T-A05/check.py`、`python3 services/scanner/check.py`及Git工作区/暂存差异检查；本次文档检查通过：37项任务、123项功能映射、1350个相对文件链接、24项安全映射及4个检查器反例；D08交接/依赖检查与Git差异检查也通过。链接检查只验证目标文件，不代表全部锚点、渲染或UI验收。纯文档变更不重跑此前196项本地测试或74条真实执行。此前结果仍标为本轮PR审查记录，详见[review-verification.json](review-verification.json)，不是本次知识收尾重新运行的结果。

## 清场预览与范围外项

本次仅有以下清场候选，均保留至用户看完汇报并确认：

- `/tmp/luojia-d08-knowledge`：本次独立文档worktree，发布并核对后不含唯一未集成改动。
- `/tmp/luojia-d08-knowledge-inventory.txt`：只读盘点清单。
- `/tmp/luojia-d08-knowledge-files.txt`：版本管理文件清单。

没有新增任务分支；无远程分支删除候选。不删除当前服务器D08部署/镜像/activation、正式证据、平台数据/凭据、B04运行态、B05分支及其任何文件。pending仅为本次复核现场清理；B08/C08等后续能力为out-of-scope。warning：工具发布者签名未核验、固定文本演示不等于生产供应链/任意输入安全，继续保留原范围限制。
