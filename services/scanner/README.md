# 扫描服务（D）

版本 `d01-design-v0.1-draft`，2026-11-07，**用户已确认 W1 评审通过并标 Done；A03 核心采用与后续领域签核另行确认**。D01 当时只交付设计、Schema/样例和静态检查。T-D08现已完成固定无害单服务器演示的专用容器、真实七规则扫描、报告通路及生命周期检查；结果与范围见下节。正式平台接收/合并接线由B08/C08另行完成。完整产品目标仍是全面复刻 GitHub；本稿只交付 P0 secret/SAST/SCA 与独立恶意包情报的支持设计。AI 不能代替任一确定性检查。

D01 W1来源、不可变源码 SHA/许可文件摘要见 [sources.json](../../docs/acceptance/evidence/T-D01/sources.json)，版本化输入见 [设计示例](../../docs/acceptance/evidence/T-D01/design.example.json) / [Schema](../../docs/acceptance/evidence/T-D01/design.schema.json)。只核验元数据和文档，没有核验二进制/镜像摘要、兼容性或性能。后续采用前需重新检查安全公告、二进制签名/摘要、上游依赖许可和目标平台兼容，不能从“最新版本”推导安全。

## T-D05 候选实现

SAST、依赖解析/增量、双情报及C04候选适配见 [SUPPLY.md](SUPPLY.md)。当前受控profile尚待领域/独立评审；真实状态与未完成项见 [T-D05交接](../../docs/planning/ai-handoffs/T-D05/handoff.json)，不沿用D08或W1结果作为D05通过。

## T-D08 当前可用实现（2026-11-14）

版本 `d08-secret-v1`。`luojia_scanner/objects.py` 验证只读对象快照并遍历可达历史，`engine.py` 提供固定 Gitleaks 进程适配，`service.py` 输出脱敏的单能力报告。没有公网端点、Git/hook 安装、平台写权限或调度器；B/C 配置方案见 [具体文件与接口](../../docs/acceptance/evidence/T-D08/bc-configuration-proposal.md)，真实状态见 [D08 交接](../../docs/planning/ai-handoffs/T-D08/handoff.json)。后文 D01 中的“本轮”指原 W1 设计，不能沿用其 NOT_RUN 覆盖新的实测，也不能把新替身测试当作真实扫描。

运行时仅需 Python 3.11+ 标准库，**无需在输入仓库安装任何依赖**。profile 与工具候选锁见 [profile.lock.json](luojia_scanner/profiles/profile.lock.json)，保留上游 [MIT 通知](luojia_scanner/profiles/GITLEAKS-LICENSE)。本地检查从项目根运行：

```sh
PYTHONPATH=services/scanner python3 -m unittest discover -s services/scanner/tests -v
python3 -m unittest discover -s tests/regression/secret_scanning -v
python3 services/scanner/check.py
```

真实扫描镜像自带固定Gitleaks；本地测试替身与真实打包的区别见[运行手册](../../infra/scanner/README.md#真实工具与测试替身)。前两项只运行本项目可信测试及显式进程替身，不执行 Gitleaks、Git 仓库内容或外部服务。这些本地命令只证明协议逻辑；另有本轮服务器真实Gitleaks结果：50条原生形状的20正例阻断、30负例无对应发现，ignore正例仍命中。D03 `LJ-SECRET-MARKER`只在独立demo规则更新配置中验证“更新后历史重扫发现”，不混入正式七规则。

输入 `d08-objects-v1` 由可信控制器提供，形状见 [Schema](luojia_scanner/protocol.schema.json)；运行验证还检查 ref 语法、Git OID、base64、类型/可达闭包与预算，不以 JSON Schema 代替语义验证。控制器需先验证任务/用户授权、Git原生完整性、权威 refs 完整性、固定样例准入和包体大小（8MiB）；解析wire必须用 `objects.load_wire` 拒绝重复字段。不得接受用户自报的 refs、对象来源或已清洁缓存。当前只支持 SHA-1 Git 对象；SHA-256 仓库不适用且不得隐式转换。

内部调用形状（只能在受审扫描容器内接入真实工具）：`service.scan(snapshot, updates, mode, engine, budget=Budget())`。`updates` 为整组 `{ref,old_oid,new_oid}`，全零表示新建/删除；拒绝重复 ref 与 stale old。`mode=initial/rules/reconcile` 扫描更新后全部 refs；`push/incremental` 扫更新后 refs 的**完整祖先**，不使用 `--not --all` 或仅末次工作树，允许 tag 指向 commit/tree/blob/嵌套 tag。逐对象去重但不复用跨任务清洁缓存。删除-only 输出明确空覆盖，仍非删除权限许可。规则变化使用 `rules`，C 的调度器/定时 refs 对账负责触发；D08 不创建持久任务或代替 C04。

固定七规则从 D01 指定上游配置导出 regex/entropy/keywords，移除全局和规则内 allowlist，不扩展上游默认集。不 checkout，不让仓库路径进入文件系统；blob/commit/tag文字与tree条目名称均作为有界对象文本扫描。固定 `--config`、隔离HOME/工作目录、空ignore、`--ignore-gitleaks-allow`、无baseline；仓库规则/ignore/filter/submodule/install脚本只作对象数据。所有对象以OID命名的独立只读文本文件置于私有临时目录，单次Gitleaks dir扫描；不使用仓库路径，且不同对象不会拼接误匹配。保留单对象stdin接口用于协议测试。10秒总超时仍拒绝，不减少历史覆盖。大于1MiB对象、4MiB总对象、5000对象/128refs/20000边、1000发现、二进制/未知编码、归档、symlink/gitlink及本profile不支持的路径均failed/partial/unknown；这些更严限制不改变 B08 的100MiB大小关。

报告版本 `d08-secret-report-v1` 绑定输入/更新/mode、profile、工具版本、root和全部covered OIDs，记录UTC生成和24小时到期。C仍须核对当下profile/策略/输入变更使旧结果立即失效。发现仅含固定rule/行/OID/类型/路径摘要/fingerprint；不复制原始密钥、Match/Line/File/作者或工具日志。路径摘要 `SHA256(tree_oid + NUL + entry_name)` 可由C授权视图映射路径，避免文件名自身含秘密泄漏。缺规则/缺对象/损坏/工具故障/超时/超限都不得放行。

`status=succeeded` 与 `verdict=pass/block` 分开；pass只表示所声明refs的七规则文本扫描无发现，不能说明SAST/SCA/恶意包/AI通过或不可达历史清洁。报告明确 `authorization=NOT_A_PERMIT`、`cleanup=NOT_VERIFIED_BY_ADAPTER`；摘要不是生产者认证。`report.usable` 提供单个secret子检查的数据验证：默认拒绝，只有C从可信台账提供当前绑定/profile/完整对象集合并独立确认producer与cleanup后，才核对摘要、执行/覆盖/发现和严格24h时效；它不消费nonce或签发合并许可。C必须从作业外确认worker身份/分配/nonce、输入/候选/策略/profile与时效及B可信清理回执，缺失/过期/来源不可信拒绝。B08接收正式refs的整组拒绝需另行真实接线验证。

真实工具仅在D08专用受限容器内处理封存D03样例，操作入口见 [infra/scanner](../../infra/scanner/README.md)。受验运行源码 `18051ca5d9d92ff7c1575f6db294951c025167d7`；72固定case/74条执行符合预期，清理失败注入与孤儿恢复另有真实容器证据，残留0、平台不变。首次逐对象启动在10秒内未完成，已保留失败并改为单次dir扫描，预算与覆盖未放宽；[实际证据](../../docs/acceptance/evidence/T-D08/README.md)。本轮作者严格自查依据用户明确例外，不冒称独立评审。

官方linux-amd64发布包与二进制SHA256已锁定，MIT保留；`prepare_tool.py`仅准备工具字节，扫描在容器运行。`profile.lock.json`负责程序/规则候选锁，其image_digest=null/PREPARED_NOT_ACTIVATED不承担部署状态判断；实际不可变镜像ID与源码/包摘要/激活绑定以 [runtime-preparation.json](../../docs/acceptance/evidence/T-D08/runtime-preparation.json)为准，避免把镜像自己的ID写进镜像内容形成循环。发布者签名未核验，不作生产供应链认可。上游dir模式对部分不可读/二进制文件可能跳过，当前结论仅限已验证可读、平面UTF-8的固定样例，不开放任意输入。

## 工具、规则许可与能力分离

| 能力 | 候选固定版本 / 源码 SHA | 许可与来源 | 首批范围与限制 |
| --- | --- | --- | --- |
| secret | Gitleaks `v8.30.1` / `83d9cd684c87d95d656c1458ef04895a7f1cbd8e` | MIT；[发行](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1)、[规则](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/config/gitleaks.toml) | 文本秘密规则；不判断凭据在线有效性，不承诺所有格式；不代替 SAST/SCA |
| SAST | Semgrep CE `v1.184.0` / `ac37d1f6e47b17648b8f854d6e2f2d72fade2567` | CE 引擎 LGPL-2.1；[发行](https://github.com/semgrep/semgrep/releases/tag/v1.184.0)、[许可分类](https://docs.semgrep.dev/licensing) | Python、JavaScript/TypeScript；受控本地规则；CE 不承诺商业跨文件分析或 Supply Chain 能力 |
| SCA | OSV-Scanner `v2.7.0` / `bfe2f84abd2f09fe0b83ba7f6dad40d296762f40` | Apache-2.0；[发行](https://github.com/google/osv-scanner/releases/tag/v2.7.0)、[支持](https://google.github.io/osv-scanner/supported-languages-and-lockfiles/) | 只解析明确清单和精确版本，对本地可信漏洞快照匹配；不是恶意代码检测 |
| 已知恶意包情报 | OpenSSF malicious-packages 源码/数据元信息 `e39cb5053ace9f276ccacd176f12cd7e3d1330e3`（2026-11-06 UTC） | 仓库 Apache-2.0；[固定快照](https://github.com/ossf/malicious-packages/tree/e39cb5053ace9f276ccacd176f12cd7e3d1330e3) | npm/PyPI 精确来源、包、版本；报告库不是完整恶意软件识别器，可能含研究/边界记录，需要分类复核 |

Semgrep 维护的公共规则受 **Semgrep Rules License v1.0** 限制，不能由 CE 引擎的开源许可推出托管扫描服务可直接分发/使用全部规则。本设计选择**项目原创规则设计**，不拉取 `auto`、`p/default`、Pro 或公共规则包；D01当时尚未发布实际规则。T-D05现已实现七条原创规则，负责人在PR #30明确选择MIT；许可通知和锁定摘要见 `luojia_scanner/supply/profiles/`，仅适用于该规则与profile，不覆盖上游或整个仓库。负责人于 2026-11-18 明确批准 PR #35 当前七条原创规则及其 profile 用于 C08 的 SAST/SCA 门禁，批准原文、规则 SHA-256 和范围已记录于 `supply/profiles/profile.lock.json`。只有独立登记的 C08 assignment、获准 profile、可信且未过期的官方情报、完整覆盖及真实执行/清理证明齐备时才可入账为 pass；合成演示仍不具备放行资格。若希望使用公共规则，由 A 先确认本项目用途及相应授权，再另行评审；本轮没有进行法律结论签署或联系供应商。

Gitleaks 保留 MIT 通知；固定上游配置后由平台导出受审子集，记录生成配置的 SHA-256，不直接继承上游全局 allowlist（例如示例密钥排除），不能让它削弱平台测试或策略。OSV 程序 Apache-2.0 **不等于全部漏洞数据采用同一许可**：[数据来源表](https://google.github.io/osv.dev/data/)列出不同来源及许可，镜像时保留来源/署名/撤回记录；OpenSSF 数据和程序也分开记账。不运行 OpenSSF 的分析脚本，不下载其中提及的包或载荷。

## 首批支持矩阵

| 对象 | 支持候选 | 完整性条件 / 缺口 |
| --- | --- | --- |
| secret | UTF-8 文本；AWS、GitHub/GitLab Token、私钥块、OpenAI/Anthropic key 形状 | 平台规则 ID 与输入清单完整；二进制/未知编码/加密/嵌套归档不承诺；发现目标无法解析时明确 partial/unsupported，不静默绿色 |
| SAST Python | `.py`；SQL 字符串拼接、shell=True、路径拼接危险用法 | 仅下表具体规则；动态调用、跨文件/跨语言数据流、框架特殊净化需另扩展规则，不能推导全语言无漏洞 |
| SAST JS/TS | `.js/.jsx/.ts/.tsx`；SQL 拼接、exec、innerHTML、路径拼接 | JSX/TS 语法和规则逐例实测；解析错误/隐式忽略/超限均为 coverage_gap |
| npm | `package-lock.json` v2/v3，`packages` 完整解析，含传递依赖；public registry 来源可核对 | v1、yarn/pnpm/Bun、Git/URL/path/workspace 依赖、缺 resolved 来源、私有 registry 未映射均不在本 profile；不自行联网补全 |
| PyPI | 扁平完整依赖清单 `requirements.txt`，每项 `name==精确版本` | 清单需声明含传递依赖及目标环境；普通手写直接依赖列表不能证明传递完整；range/wildcard、marker、extra、editable、URL、`-r/-c`、动态版本/来源不明记 partial；不运行 pip freeze/install |
| 无适用内容 | 由控制面核对完整候选文件清单及平台 profile 后给理由 | scanner skipped/空报告/0 findings 均不能证明不适用；secret 历史范围不能随文档变更自动省略 |

PyPI 包名按规范化规则处理（大小写及 `-_.` 等价），npm 保留 scope；比较 `(registry/source, ecosystem, normalized_name, resolved_version)`。私有包同名不套用公开情报，也不能因来源未知而报安全。撤回 advisory、无法解释的版本范围、严重性缺失/冲突需要可信重新计算；不能猜低风险。

## 受控规则与严重性

以下为规则设计，**blocking 资格需 D03 正负例、D05/D08 实扫和领域评审通过后才冻结**。规则集变化产生新摘要，触发重扫与旧结果失效。

| 规则 ID | 语言/边界 | 正例 / 对照负例 | 候选判定 |
| --- | --- | --- | --- |
| `aws-access-token`、`github-pat`、`github-fine-grained-pat`、`gitlab-pat`、`private-key`、`openai-api-key`、`anthropic-api-key` | Gitleaks 固定源码配置内已核对 ID | 人工生成匹配形状 / 缺字符或环境变量占位；不得在线校验 | 高置信命中 block；未知真实性继续阻断，熵单独信号 review |
| `LJ-SECRET-MARKER` | 仅测试规则，不进生产；前缀 LJ_TEST_ONLY_DO_NOT_AUTHENTICATE | 明确无效标记 / `<configured-by-environment>` | 测试阻断行为，不代表原生供应商规则通过 |
| `LJ-PY-SQL` / `LJ-JS-SQL` | execute/query 参数 SQL 拼接；只承诺匹配模式 | 拼接用户输入 / 参数化绑定 | 已复核危险模式 High；复杂框架不在规则范围 |
| `LJ-PY-SHELL` / `LJ-JS-SHELL` | shell=True / exec 接收不可信字符串 | shell 拼接 / 固定程序与分离参数 | 已复核命中 High；固定参数不是所有 shell 安全的证明 |
| `LJ-PY-PATH` / `LJ-JS-PATH` | root 与输入路径直接拼接 | 直接拼接 / 经过调用方受审边界校验的路径变量 | High 候选；负例只测规则，不能证明校验函数存在或正确 |
| `LJ-JS-XSS` | innerHTML 不可信赋值 | innerHTML / textContent | High 候选；上下文净化/模板 API 需另验 |

`fixtures.json` 中七组 SAST 对照与秘密标记共 16 条，另有 4 条 SCA 对照；所有内容作为 JSON 文本，禁止 import/执行。上游秘密规则的形状配方另列在同文件；D03 只在临时受审样例仓库生成，不使用真实密钥或可认证账号，不以测试标记命中替代原生规则验收。

SCA 严重性候选（[CVSS官方分级](https://www.first.org/cvss/v4.0/specification-document)）：可信 CVSS v3/v4 基础分数 `[9,10]` Critical、`[7,9)` High、`[4,7)` Medium、`(0,4)` Low、`0` None（评分为0不覆盖其他阻断条件）；保存原始评分体系/向量/来源与映射版本 `d01-severity-v0.1`，缺失、解析失败或源间冲突记 unknown/review 并阻止必需门禁。OSV 的字符串字段不能直接当数字分数；须经受审 CVSS 库计算。已知恶意包类别独立阻断，不靠 CVSS；边界/研究记录先限制为 review，不以“研究”自动放行。Semgrep 的 ERROR/WARNING/INFO 不是 CVSS，阻断只由固定项目 rule ID 的批准策略映射。

沿用 T-A10 候选：新增/升级/新情报识别 High/Critical SCA、任意候选已冻结高危 SAST、真实秘密和精确已知恶意包阻断。既有非恶意漏洞仅有可信基线和负责人/14 天期限时可治理；密钥/恶意包无此豁免。低风险只提示，unknown/缺覆盖始终不能放行。规则发现、执行成功、覆盖完整和策略通过是四项不同结果。

## 规则、情报新鲜度和供应链

漏洞库与恶意包库分别记录 origin、不可变快照/清单 SHA-256、源时间、抓取时间、覆盖生态、撤回记录和验证身份。每 24h 同步，**48h 到点失效**；报告 24h 到点失效，任一候选/工具/规则/策略/情报绑定变化立即失效。时间用可信 UTC，未来时间或时钟未知为 unknown。

定时可信更新器在受限出口下载已批准官方数据；扫描 worker 默认断网读取只读快照。刷新失败可继续使用完整可信且未过期缓存；本地复制/重新打时间戳不能洗新鲜度。无更新的源需保存可信上游检查记录，数据本身的提交时间和同步成功时间分别记；缺少可核验的最新性依据不报 fresh。快照验签/摘要/清单、原始字段和匹配语义损坏均阻断，不能只因 HTTP 200 算更新成功。当前 `sources.json` 仅核对上游 SHA 和文档，**没有生产漏洞数据库、恶意包镜像或其完整性证明**。

[OSV API](https://google.github.io/osv.dev/api/)当前文档未声明 API 请求频率限制，但 HTTP/1.1 响应上限 32MiB；`querybatch` 的分页必须收齐，不能只用首屏。它不是本项目 SLA。本 profile 禁止向公网查询私有包/仓库名和版本；后续确需查询，由 A/D 明确数据范围，设置有界超时/重试、响应上限及完整性校验。离线匹配仍需证明所有所选生态的库完整，不把 `--offline-vulnerabilities` 当新鲜度保证。

## 输入输出、执行及资源假设

可信控制器只接收授权仓库的固定 SHA/候选树、受控 `tool_profile` 和只读对象清单，不接受用户 shell、镜像、规则、路径或回调 URL。执行节点与平台/数据库分离；一次性环境，无特权、宿主 socket、平台数据卷或管理凭据。先 B04 基础隔离通过，后 D04/D05/D08 动态扫描；本轮没有创建 worker 或启动作业。

扫描不运行仓库安装/构建、Git filter、submodule、包管理器、插件、远程 include 或生成代码。安全提取器按对象读取，拒绝目录逃逸/符号链接/炸弹，不把仓库文件名拼接 shell。平台规则及 HOME/环境配置隔离；清除仓库 `.gitleaks*`、`.semgrepignore`、`osv-scanner.toml` 等影响扫描的能力，原文件仍在对象清单中作为数据审查。不能仅加 `--no-git-ignore` 就宣称覆盖完整。

| 预算 | 起始假设 | 后续冻结与验收 |
| --- | --- | --- |
| 接收 | 单 blob 100MiB（严格大于拒绝）；10s；解压512MiB/50000对象；账号并发2 | 延续安全方案，B08/D08 按 HTTPS/SSH、冷热启动、最大/超量历史、多ref实测；入口/pack限制须早于hook |
| 异步单扫描 | 2 vCPU / 2048MiB / 临时盘4096MiB / 120s / 并发1 | B 的执行区候选总量8vCPU/16GiB不能被误当本任务可用配额；B04/D05测试峰值与销毁，不足即排队/拒绝 |
| 输入完整性 | 每源码文件1MiB；依赖10000项 | 超出不截断为成功；partial+unknown阻门禁，另评审更大profile |

预算都是 `assumption_pending_B`，未测吞吐、p95 或成本。B 用最大有效/超过1单位/并发/重启、规则损坏/超时/OOM做正负例，记录峰值CPU/RSS/磁盘/墙钟、p50/p95与正式ref；预算不足先保持拒绝并评审资源调整，不缩减必需覆盖。

输出候选字段及 shared files 的具体评审项见 [评审稿](../../docs/acceptance/evidence/T-D01/review-draft.md)。脱敏发现包含 rule、severity、path/line、fingerprint；原始秘密/提示词不进日志。报告ACL每次重验，C负责身份/任务nonce/摘要验真；退出0、同名状态和签名字段文本都不能证明来源。

## 后续验证入口与交付

本轮真实可运行命令只有：

```sh
python3 docs/acceptance/evidence/T-D01/check_static.py --self-test --report docs/acceptance/evidence/T-D01/static-report.json
git diff --check
git diff --cached --check
```

静态检查 Schema/引用/无害数据摘要/反例拒绝；不是扫描器或生产门禁实现。未来命令草案须在版本安装和 B04 隔离通过后由 D05/D08 对 `--help` 与真实配置核对：Gitleaks `git`（完整可达历史/受控增量）与 `dir` 分开；强制平台 `--config`/redact，不使用用户基线；Semgrep `scan --config <平台本地规则> --metrics off --disable-version-check --disable-nosem --no-git-ignore --strict --json` 并核对 errors、paths/skipped 与完整对象清单，不能把这些选项当消除了所有内置跳过；OSV-Scanner v2 `scan source` 的离线数据/清单参数由固定版本确认，禁止复制旧版文档命令直接验收。所有工具退出映射/脱敏还需实测。

[22 组后续用例](../../docs/acceptance/evidence/T-D01/cases.json)覆盖 SC-03–05/08/10–16/18–21/24/26/28–34/36–39；逐例记录目标版本/身份/候选、精确命令、预期与实际、正式ref/台账/ACL和清理，全部 `NOT_RUN`。D03 将固定对象设计物化；D05/D08 分别真实验三类，D04 复核隔离，C07/C08 验全入口/伪状态/最终ref，D09 补绕过；AI 仅在 A07 选择后进入 D06。
