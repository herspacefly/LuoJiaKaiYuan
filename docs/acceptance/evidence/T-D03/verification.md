# T-D03 本地验证记录

日期：2026-11-08（Asia/Shanghai）。执行者：D 角色 Codex，GitHub 认证身份 `JJLR7`；非作者评审者待安排。功能映射：AC-PUSH/SCAN/SUPPLY/GATE/ISO/PLATFORM 的**输入准备**，场景详见样例 CATALOG，不代表这些验收已经通过。

环境：本项目独立工作副本、Python 3.12.3、Git 2.43.0；文档 Schema 检查复用已有 jsonschema 4.10.3。未安装扫描器、未启容器/服务、无 Runner/模型镜像，未调用商业 API 或外部情报；未读取平台凭据。生成/测试只使用本项目受审 D01 文本和本次自建数据。

开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，A05 PR #11 已合入，D01 PR #7/#8 已合入；C01 PR #6 的 `c01-contract-v1-draft.1` 只用于报告结构。被验证实现 SHA 在 [handoff.json](../../../planning/ai-handoffs/T-D03/handoff.json) 的 source_commit 中关联；首次运行时为该基线上的未提交工作区，静态报告保存本任务代码/清单输入 SHA-256，后续记录提交不要求包含自身 SHA。

| 类型 | 精确命令 / 操作 | 预期 | 实际结果 |
| --- | --- | --- | --- |
| 本地单元与数据完整性 | `python3 -m unittest discover -s tests/fixtures/luojia_safe -p 'test_*.py' -v` | 全部通过，故意篡改/覆盖/特殊节点返回失败 | PASS，17 tests；见 unit-output.txt |
| CLI 本地路径 | 上述 `test_cli_success_and_existing_output_failure` 调用 `generate.py generate <临时新目录>` 和 `generate.py verify <该目录>` | 成功退出0；重复生成到已有目录及篡改 manifest 后 verify 退出非0 | PASS；输出不含样例原文，真实扫描/探针标 NOT_RUN |
| Git 真实对象检查 | 上述 `test_actual_git_objects_and_strict_fsck` 经隔离环境执行 `git --no-replace-objects --git-dir <临时bare库> -c core.hooksPath=/dev/null fsck --strict --no-reflogs`，以及逐对象 `cat-file -t/-s` | 164 个对象有效；OID、SHA-256、字节数可核对 | PASS；未运行 hook/filter 或样例代码 |
| 大小边界 | 单元中读取实际 blob 大小并流式解压核对摘要 | 104857599 / 104857600 / 104857601 字节；大文件删除后的父提交仍可达 | PASS；大小门禁预期未在平台执行 |
| 文档/Schema | `python3 tests/fixtures/luojia_safe/check.py --report docs/acceptance/evidence/T-D03/static-report.json` | 完整 handoff Schema、前序交接、固定清单、十条报告结构及本任务文档链接通过 | 结果见 static-report.json；不是授权/语义门禁实现 |
| Git 差异 | `git diff --check` 与 `git diff --cached --check` | 无空白格式错误；只纳入本任务路径 | 提交前运行，结果见进度记录 |
| 真实扫描、平台接收/合并、CI/隔离执行 | 未运行 | B04 及相关任务门禁通过后才执行 | NOT_RUN |
| 非作者评审 | 未取得 | C/B 相应领域审阅固定源 SHA 和逐例预期，A 协调 | NOT_RUN；不标 Done |

17 项检查验证两次生成清单一致、D01 原对象字节与 JS/TS 扩展、真实历史/tag 可达性、多ref/删除/旧OID数据、SCA 来源/固定版本替身、报告对照/伪造/缺失/过期输入、路径/归档仅按数据读取、覆盖已有目录拒绝、篡改对象/ref/manifest/额外hook文件拒绝、文件系统 symlink/FIFO 拒绝、宿主 Git 环境不影响检查与 CLI 正负路径。它们没有启动任何真实扫描/门禁，测试中“拒绝”指生成器/校验器拒绝坏产物，不指 Gitea 已拒收。

预期输入总计：59 个仓库样例、61 个 refs、164 个去重对象、9 组接收事务、19 条报告/状态/情报输入、11 条路径字符串。原生 secret 匹配候选、报告语义/ACL、事务原子拒收、隔离和情报新鲜度的真实实现均仍需下游验证；Schema 合法不能证明可信，故意保留矛盾的两个报告应被 Schema 拒绝。

数据清理：自动生成的 bare 库、100 MiB 对象和 CLI 负例输出仅位于本次 `TemporaryDirectory` 中，测试退出自动清理；保留此目录下的脱敏结果及源码固定清单。未删除任何真实数据、他人文件或远端分支。

最终判定：本地输入准备可供开发/评审；最终验收待非作者评审。B04 缺失不妨碍本任务生成/校验，但任何后续执行探针/扫描必须先通过该门禁。A05 的既有结项授权不扩展为本任务自审自批。
