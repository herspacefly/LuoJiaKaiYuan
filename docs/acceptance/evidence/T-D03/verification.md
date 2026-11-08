# T-D03 本地验证记录

日期：2026-11-09（Asia/Shanghai）。原作者 JJLR7；本轮由 Codex 依用户授权修复、复验和合并，GitHub 认证身份 `herspacefly`。功能映射：AC-PUSH/SCAN/SUPPLY/GATE/ISO/PLATFORM 的**输入准备**，不是这些能力的真实验收。

环境：独立 D03 worktree、Python 3.12.3、Git 2.43.0、已有 jsonschema 4.10.3。主工作区 B02 的未提交改动保持原状。未安装扫描器、启服务/容器、执行样例或调用模型/外部情报。

开发基线 `bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，A05 #11、D01 #7/#8、C01 #6 已合入。修订源码 `0cb9437f0c496c7a72b97f57de32e90766cec02e`；后续交接与报告提交不改变被验证实现。静态报告记录代码、清单、授权与交接输入 SHA-256，排除报告本身以避免递归。

| 类型 | 精确命令 / 操作 | 实际结果与边界 |
| --- | --- | --- |
| 缺陷回归 RED | `PYTHONPATH=tests/fixtures/luojia_safe python3 -m unittest test_generate.FixtureTests.test_native_shapes_include_near_misses_and_ignored_exact_positive test_generate.FixtureTests.test_short_native_negative_exposes_prefix_only_detector test_generate.FixtureTests.test_native_ignore_positive_exposes_repository_ignore_mutant -v`；在旧生成器配新增测试时运行 | exit 1，43 个缺项失败；[regression-red.txt](regression-red.txt) 保留修复前证据，不是当前失败 |
| 当前完整单元 | `python3 -m unittest discover -s tests/fixtures/luojia_safe -p 'test_*.py' -v` | PASS，31 tests，18.970s；[unit-output.txt](unit-output.txt)；其中21项数据/生成器回归、10项结项状态反例 |
| Git 对象/CLI | 上述单元调用隔离环境的 `git --no-replace-objects --git-dir <临时bare库> -c core.hooksPath=/dev/null fsck --strict --no-reflogs`，逐对象 `cat-file -t/-s`，以及 `generate.py generate/verify` | 250 个有效对象，OID/摘要/大小、确定性、篡改/额外文件/symlink/FIFO拒绝通过；已有目录不覆盖；不执行 hook/filter/样例 |
| 原生形状/故障替身 | `test_native_fixture_bytes_match_pinned_rule_shapes_only` 和两项故障替身回归 | 50 条原生样本的固定正则/熵形状检查通过；只认前缀、信任仓库ignore的故障替身被新样本揭露；不是 Gitleaks 实扫 |
| 大小边界 | 单元流式核对真实 blob 与历史可达性 | 104857599 / 104857600 / 104857601 字节；删除后仍可达；不是平台拒收验收 |
| 文档/Schema | `python3 tests/fixtures/luojia_safe/check.py --report docs/acceptance/evidence/T-D03/static-report.json` | 结果见 [static-report.json](static-report.json)：完整 handoff、授权范围、固定清单、前序、链接及10条报告结构正反例；2条矛盾报告按预期无效 |
| Git 差异 | `git diff --check`、`git diff --cached --check` 及暂存范围/凭据形状审阅 | 提交前运行；只含D03实现与必要结项文档，无生成大对象或真实凭据 |
| 真实扫描/平台/CI/隔离执行/动态探针 | 未运行 | NOT_RUN；由下游在 B04 和相应门禁通过后执行 |
| B/C 具名人工评审 | 未取得 | NOT_RUN；本次按 [用户专项授权](user-confirmation.md) 结项，不伪造批准 |

输入总计：89 个样例、91 个 refs、250 个去重对象、9 组接收事务、19 条报告/状态/情报输入、11 条路径字符串。原59个样例中，仅 `ignore-attempt` 的提交因修正无效忽略配置而变化；D01三提交/20blob与原native正负例OID保持。新增30条分别补足10种原生形状的缺前缀/定界、长度不足、完全相同token加有效ignore配置。

[review.md](review.md) 记录原问题、修复和源码复核。实际门禁、来源授权、时效控制、覆盖范围和原子拒收仍由下游验证。自动临时bare库由 TemporaryDirectory 清理，正式清单、测试、日志和交接保留。D03结项只接受输入准备与本地验证。
