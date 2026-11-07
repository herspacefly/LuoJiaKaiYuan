# T-D01 W1 静态证据

本目录交付工具/规则/情报/数据范围的**设计证据**。2026-11-07 用户确认 W1 评审通过并要求 Done，见[确认记录](user-confirmation.md)；原 PR #7 已合入，收尾状态见[核对与清场预览](closeout.md)。不安装运行依赖、不运行扫描器/上传代码/模型或平台；所有真实扫描、CI、隔离、API、模型均 `NOT_RUN`；W1 评审通过由用户转述确认，未提供的各领域具名签核不冒签。静态通过不等于生产门禁、工具规则语法或真实检测率通过。

| 文件 | 用途 |
| --- | --- |
| [sources.json](sources.json) / [collector](collect_sources.py) | 固定官方工具源码/许可摘要与15个官方文档读取结果；不是二进制或数据库镜像证明 |
| [design.schema.json](design.schema.json) / [design.example.json](design.example.json) | W1候选、规则/覆盖、新鲜度/限额、AI禁用设计的严格数据约束；不是生产policy执行器 |
| [fixtures.json](fixtures.json) | 20条无害文本数据及7个上游secret规则配方、3提交对象链设计；内容不执行、不安装任何包 |
| [cases.json](cases.json) | 22组后续真实正向/失败/越权验收设计，全部NOT_RUN，关联既有SC与后续任务 |
| [review-draft.md](review-draft.md) | A/B/C共享安全、ADR、来源、契约、验收章节的可应用建议与待决项 |
| [check_static.py](check_static.py) / [static-report.json](static-report.json) | 本次静态验证入口和实际报告；自测只证检查器可拒绝坏输入 |

在仓库根运行：

```sh
python3 docs/acceptance/evidence/T-D01/check_static.py --self-test --report docs/acceptance/evidence/T-D01/static-report.json
git diff --check
git diff --cached --check
```

用现有Python3与jsonschema 4.10.3；依赖缺失则明确失败，不安装或静默略过。检查器默认离线，按Schema校验设计、语义边界/固定来源映射、UTC/日期/案例覆盖、fixture blob/tree/commit计算及防伪完成状态、交接和相对链接。自测注入放宽安全约束、少工具/少反例、坏SHA、伪运行PASS、过期/未来资料和越界路径，须全部拒绝。它没有启动协议替身服务或运行生产门禁逻辑。

`sources.json`的文件hash是核对时页面正文摘要，不能保证未来页面不变；要更新元数据可单独运行 `python3 docs/acceptance/evidence/T-D01/collect_sources.py`（官方只读GET，使用现有gh安全认证、不输出Token、不发源码/包名）。更新后人工核对内容再重跑静态检查；HTTP200仅证明读取成功。初次匿名GitHub API返回403 rate limit，随后改用现有gh认证只读接口成功，无安装/权限变更。工具版本在collector内固定，升级须人工评审，不自动追latest。

固定Git标识由Git对象编码规则计算（blob/tree/commit，UTF-8/LF、文件100644、固定作者/时间/父节点）。这些对象**尚未写入任何测试Git仓库**；D03在临时库物化并核对OID后，才可宣称实际样例仓库固定SHA。`LJ_TEST_ONLY_DO_NOT_AUTHENTICATE`与`LJ-TEST-*`纯合成，不是真秘密/漏洞库/恶意包，也不验证原生供应商规则；SCA包不安装，SAST片段不执行。future实扫必须另外保存版本/规则/来源/完整清单/行号与正负例结果。

初次设计在D独立worktree进行，基线 `30bdbb58988bf309f53ca2c19147f7a61d6673cf`；源代码/文档检查提交见[交接](../../../planning/ai-handoffs/T-D01/handoff.json)。使用B01已合入设计作资源背景，未读取/依赖未合并C01实现；契约仅按当前基线v0.2提出评审稿。该初次设计只编辑scanner/ai说明和本目录/本任务交接，保留原工作区C01改动。当前收尾基于已合入C01/D01的merge2216a3d，同步D01现役入口/状态并验证已合入C01静态契约兼容；未改其领域契约。

后续验收按[安全专项](../../security-cases.md)与[证据模板](../../evidence-template.md)，记录实际命令、工具/规则/情报摘要、身份、repo/head/base/candidate、预期/实际、ref不变/报告ACL/清理。替身、真实扫描和最终平台绕过验证必须分开；本任务 W1 结项以用户确认记录为准；A03、B/C资源/接口及供应商采用仍待后续领域决定，不借用文档 Done 代替。
