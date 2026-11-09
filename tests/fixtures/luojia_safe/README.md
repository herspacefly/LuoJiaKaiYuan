# T-D03：项目自建无害输入集

版本 `d03-fixtures-v1.1`。仅为 C07/B08/D08/D05 提供固定输入与预期，不实现扫描器、接收门禁或合并控制。依赖 A05 PR #11 与 D01 PR #7/#8 的已合入设计；C01 `c01-contract-v1-draft.1` 仅作为报告形状来源，未冻结为运行接口。v1.1 补齐 D01 原生密钥配方中的近似负例和 ignore 正例；原 D01 三提交、20 条文本 blob、原始 native 正例/占位负例的 Git 对象不变。

## 生成与核验

从仓库根运行，Python 3.10+ 与 Git 即可；本轮实测 Python 3.12.3、Git 2.43.0。生成器、验证器和单元测试无需第三方依赖。默认生成完整样例，包含 **104857599、104857600、104857601 字节**的真实 blob，不使用尺寸替身、不提交大对象。重复内容会被 zlib 压缩；逻辑大小合计约 300 MiB，生成时流式处理，磁盘占用远小于逻辑大小。真实扫描仍需按逻辑大小分配预算。

```bash
fixture_root="$(mktemp -d /tmp/luojia-d03-manual-XXXXXX)"
python3 tests/fixtures/luojia_safe/generate.py generate "$fixture_root/suite"
python3 tests/fixtures/luojia_safe/generate.py verify "$fixture_root/suite"
python3 -m unittest discover -s tests/fixtures/luojia_safe -p 'test_*.py' -v
```

`generate` 要求输出目录不存在；已有目录直接失败，不覆盖、不清理调用方数据。失败的部分输出保留供检查。示例父目录由调用方持有，完成使用后只清理自己创建的该目录。自动测试均用 `TemporaryDirectory` 并自行清理。请将产物放在临时目录，禁止加入项目 Git 历史；本目录 `/generated/` 另有局部忽略保护。

`verify` 重建规范输入，与已评审固定清单及所有产物字节核对，再执行可信 Git `fsck --strict`；拒绝缺文件、额外文件、篡改对象/ref/清单、文件系统符号链接及 FIFO 等特殊节点。生成的 bare 仓库只含数据对象，Git 配置和环境隔离；不调用 checkout、filter、submodule、包管理器或安装钩子。固定 OID/SHA-256 基于未压缩对象内容；同一运行时重建也核对压缩文件字节，不将不同 zlib 版本的压缩字节声明为跨版本接口。

## 文件与消费方式

| 生成产物 | 用途与消费规则 |
| --- | --- |
| `fixtures.git/` | 无工作树的 bare 样例仓库；按 manifest 中固定 OID 读取对象，不执行样例内容 |
| `manifest.json` | 89 个样例、91 个 ref、250 个去重对象的类型/字节数/SHA-256，以及每例 commit/tree/blob/mode/规则/预期/场景 |
| `transactions.json` | 9 组临时接收事务的 `preexisting_refs` 与 `updates(ref, old_oid, new_oid)`；new/old 为零的删除/新建分开，整组预期保留 |
| `intelligence-double.json` | 明确标注非官方的漏洞/恶意包两类替身；固定虚拟 UTC 时钟与48小时到点失效边界，禁止当真实情报库 |
| `reports-double.json` | 19 条报告/同名状态/失效或缺失情报输入；含完整对照、越库/旧head/错tree/旧策略/篡改摘要/覆盖缺口/失败/过期反例 |
| `path-probes.json` | 11 条路径数据，含安全相对路径、Unix/Windows 越界、NUL、特殊文件名；不能作为宿主路径解析 |

仓库中的 [expected-manifest.json](expected-manifest.json) 是固定输出清单，[CATALOG.md](CATALOG.md) 是逐例预期。生成内容改变时，`verify` 与测试会因固定摘要变化而失败；必须审阅源数据/规则变化，更新版本及清单，重跑相关检查，再由独立评审确认。不要通过直接改预期来掩盖缺陷。

D01 三个历史提交字节、20 条文本 blob 和原 ref 完整保留：`ee350fdff5b2ae4ce6d6ea7c194967ff1eb116cd` → `a358704a52045a0e55c9b0188b4409b987102ba5` → `b32bf3bf6789316112b13236833ca4340c32b822`。最终树不含秘密标记，历史仍含标记。另有轻量/附注 tag、既存另一 ref 引入、新 ref、多 ref 混合、只删 ref 和 stale old OID。`transactions.json` 是目标初态与请求描述，不是已执行的 push；生成仓库含全部源 refs，消费者须另建临时目标并按每例初态重置，不能用生成仓库的 refs 充当目标初态。

SAST 共七组修复对：Python SQL/shell/path，JS SQL/shell/path/XSS。JS 同时物化 `.js/.jsx/.ts/.tsx`；负例 commit 以正例为父，负例只预期 **候选树中的该规则**不命中，不能将全历史视作已修复或把 `approved_resolved_path` 变量当正确路径校验实现。另有范围外 Rust 输入，预期未覆盖。

7 类供应商规则按 D01 配方人工构造为 10 种形状（OpenAI 另含 proj/svcacct/admin），每种含正例、环境占位负例、缺前缀或 BEGIN 定界负例、短负例、原样正例加 ignore，共 50 条。新增样例用 `source_case_id` 关联原正例，ignore 正例复用完全相同的 token blob；负例只预期对应 rule 不命中。私钥短负例保留 BEGIN/END，缩短整个匹配跨度；仅把正文改为 63 字符仍可能被上游宽松正则匹配，不能当作正确负例。

ignore 样例中的 `.gitignore` 指向同一文件，`.gitleaksignore` 使用固定版本支持的全局 `file:rule:line` 指纹（不是无效的 `*`），`.gitleaks.toml` 使用 `[[allowlists]]`。消费者仍须强制平台规则并排除仓库配置的影响，不能把“无效 ignore 没有效果”当作绕过测试成功。

[native-rule-shapes.json](native-rule-shapes.json) 保存 D01 固定 Gitleaks 源码的 7 条正则与熵阈值，用于离线核对样例字节；来源 commit/blob/URL 在文件中，MIT 通知保留于 [native-rule-shapes.LICENSE](native-rule-shapes.LICENSE)。单元测试还验证只认前缀、信任仓库 ignore 的故障替身会被新样例揭露。此文件是样例形状参考，不是生产 profile，也没有实现 Gitleaks 的解析、allowlist、执行或覆盖语义。

私钥正文不可解析，未生成可用私钥，其余字符串均无账户绑定且从未联网验证。`candidate_native_rule_match` 是待实扫预期；原生规则、熵阈值及上游 allowlist 的实际效果仍由 D08 在固定 profile 下验收。测试标记 `LJ-SECRET-MARKER` 的命中不能替代供应商规则通过。日志与证据只记录 OID/摘要，不输出原始字符串。

SCA 输入只按文本解析，包含精确版本、npm v2 传递依赖/v3、修复/移除、同名私有源、缺来源、未知 v1、范围依赖、远程 include 与 PyPI 名称规范化。不存在可安装的测试包；名字/registry URL 都是数据，**不得请求、下载或安装**。D01 的 requirements 正例仅一条人造包，不能证明真实传递依赖完整；D05 必须单独校验目标环境和完整性声明。两个情报记录为项目自造简化格式，不声称符合完整 OSV 数据规范；后续适配由 D05 负责，不能将漏洞条目冒作恶意包识别。

报告对照输入依然没有可信身份。`trusted-control-input` 的预期是由消费者在外部测试夹具中注入受审身份、任务分配及可信台账后，再检查所有绑定和有效期；JSON 文本不能自证可信，勿将该输入发送到真实结果回写通道。`partial` 和 `tool-failed` 故意保留 `verdict=pass`，预期首先被 C01 Schema 拒绝；其他结构合法反例仍须被语义/授权检查拒绝。固定虚拟时间仅供替身，不得用修改系统时钟或重写时间戳“刷新”真实报告。

## 路径和执行探针的边界

`path-and-hook-probes` 将符号链接、安装后写固定标记的 `setup.py`/`postinstall`、远程 submodule 声明、Git filter 声明、含越界条目的 tar、特殊文件名和 HTML 字符串保存为 **Git 对象数据**。生成器没有把它们落成宿主链接或运行文件；单元测试只读对象/归档元数据，不解包、不导入。

本地生成和对象校验可运行；任何样例代码、安装/构建钩子及执行性探针只允许在 **B04 基础隔离已通过、B/D 复核的独立执行区**运行。本任务未提供绕过此条件的执行命令。禁止在平台 checkout 或运行样例。接收实验也只能针对经授权的临时实例，不能向本项目协作 `origin` 推送样例 refs/tags。C07/B08 记录实际正式 refs 原子性；D08 验密钥/历史；D05 验 SAST/SCA 和情报/覆盖，真实结果均由各自任务另供证。

## 文档和契约结构检查

该附加检查沿用前序文档检查使用的 `jsonschema`；本机已有依赖，未新装。复现环境的完整精确版本见 [requirements-check.lock](requirements-check.lock)，这不是扫描工具或产品依赖锁。缺少时可在项目被忽略的本地 venv 中安装该文件，再用其 Python 运行；不要在样例仓库安装任何依赖。

```bash
python3 tests/fixtures/luojia_safe/check.py --report docs/acceptance/evidence/T-D03/static-report.json
git diff --check
git diff --cached --check
```

检查包含 handoff 完整 Schema、本任务文档链接与格式、固定清单/目录、前序交接及十条报告结构正反例，不证明真实身份/授权、时效控制、扫描或运行隔离。实际证据见 [T-D03 验证记录](../../../docs/acceptance/evidence/T-D03/verification.md)，交接见 [handoff.json](../../../docs/planning/ai-handoffs/T-D03/handoff.json)。2026-11-09 用户授权本任务修复、复验、结项、合并与清理，范围记录见 [user-confirmation.md](../../../docs/acceptance/evidence/T-D03/user-confirmation.md)；B/C 具名人工意见仍未取得。Done 只接受本任务输入准备与本地验证，不宣称下游真实扫描或平台安全验收通过。
