# T-D05 SAST 与供应链候选实现

版本 `d05-supply-v1`。本轮只接 D03 固定受审无害输入；未知上传、任意工作流、生产门禁不属于本实现的准入范围。原 D08 secret 适配不变。七条原创规则及其 profile 依据负责人在 PR #30 的明确指令采用 MIT（见 profiles/SAST-LICENSE）；本轮由当前审查者直接复核和修复，人工领域签署未冒签。进度及真实状态以 [交接](../../docs/planning/ai-handoffs/T-D05/handoff.json) 与 [证据](../../docs/acceptance/evidence/T-D05/README.md)为准。

## 安装与本地检查

运行时新增 `packaging==25.0`（PEP 440）、`semantic-version==2.10.0`（npm 版本约束）、`cvss==3.6`（CVSS v3/v4），Semgrep CE `1.184.0` 沿用 D01 实验候选。它们是扫描服务工具，绝不安装到被扫描仓库。完整68个wheel闭包、精确版本及SHA256分别锁在 `requirements-supply.lock`（Linux glibc CPython3.12 amd64）与 `requirements-supply-musl.lock`（现有B04 Alpine基础镜像）。只接受wheel，不执行sdist构建或输入仓库钩子。

```sh
python3 -m venv services/scanner/.venv
services/scanner/.venv/bin/python -m pip install --require-hashes -r services/scanner/requirements-supply.lock
PYTHONPATH=services/scanner services/scanner/.venv/bin/python -m unittest discover -s services/scanner/tests -v
```

本地测试全部为可信合成输入、工具/Docker/控制证明替身；不运行Semgrep，不执行样例代码，不据此宣称真实扫描或ACL通过。系统无ensurepip时可使用既有合规Python环境；本轮用官方PyPI固定pip wheel校验SHA256后引导私有venv，未取得系统sudo权限、未改全局Python。

## 输入、覆盖与错误

内部函数 `supply.service.scan(value, snapshots, pins=..., engine=...)`；不新增公网端点。`value.version=d05-input-v1`，精确字段为 `version/binding/base/head/candidate/reason`；reason为initial/push/pull_request/rules/intelligence/reconcile。binding含instance_id/repository_id/pr_number/head_sha/base_sha/candidate_tree_oid/policy_digest。C控制面负责认证、当前ACL、原生Git完整性、commit到tree关系、完整文件集合及固定准入；提交者自报这些字段不构成可信输入。

每棵树为`{tree_oid,files,declarations}`；file为`{path,mode,oid,data}`，data是base64。验证所有blob SHA-1及重建嵌套tree；单文件1MiB、总4MiB、512文件、依赖10000项。拒绝绝对/穿越/控制字符路径、symlink/gitlink、归档/二进制/未知编码、重复键与超限；不截断为成功。mode100755仅作为数据，不执行。生成文件名为序号加受控后缀，输入路径从不成为Semgrep文件系统路径或shell参数。

SAST支持 `.py/.js/.jsx/.ts/.tsx`，七条原创有限模式：SQL拼接、shell=True/exec、路径拼接、innerHTML。`sast-v1.json`仅含项目原创模式，无auto/p/default/Pro/公共规则包；规则ID及严重性High由平台映射，不拿Semgrep ERROR当CVSS。固定参数关闭metrics/version/nosem/gitignore，隔离HOME和工作目录；只提取源码，仓库ignore/配置/工作流不会进入工具目录。核对工具JSON的版本、errors、paths.scanned/skipped与逐文件覆盖，缺一即拒绝。无适用源码也须完整可信清单才能解释；其他语言显示unsupported，不称全语言安全；混合语言仍扫描支持文件，保留已发现风险并报告缺口。规则只是具体语法模式，无跨文件/框架/通用污点能力承诺。

npm只支持package-lock v2/v3的完整packages、精确版本与公共registry来源，保留scope、嵌套安装位置、direct/transitive/optional/peer/dev边，校验Node查找位置和npm版本约束；缺边、不支持来源/别名/workspace/Git/URL均为gap。package.json存在时必须和锁根依赖一致；无根的D03微型样例由可信控制面补direct声明。PyPI只支持完整扁平requirements.txt，每行name==精确版本，不支持range/extra/marker/include/URL等。控制面为每份PyPI清单提供`{complete:true,source,environment,manifest_sha256,direct}`；不能把手写直接依赖列表冒称传递完整。报告明确PyPI只保留direct边与完整库存，不编造传递关系。私有同名包不会匹配公开情报，当前profile将其标为未覆盖。base/head/candidate 分别解析；旧版本的解析或情报覆盖缺口保留为 partial，但继续检查候选版本并保留其阻断发现。

## 情报和依赖审查

漏洞与恶意包为两个独立`d05-intelligence-v1`快照；精确键包含生态、注册表来源、规范化名称和版本。每个快照绑定origin/revision/source_modified_at/source_checked_at/fetched_at/expires_at、覆盖集合、原记录摘要、撤回/分类及原CVSS。源检查每24小时、48小时到点失效，报告24小时；未来时间、缺源/缺覆盖、摘要错误、未知/冲突评分均不放行。pin、上游验真及当前时间来自控制面，不能从用户报告回填；复制文件或更新fetched_at不刷新source_checked_at。

`supply.collector`提供OSV完整分页和离线投影，支持明确版本与受限OSV SEMVER/PyPI ECOSYSTEM事件范围及独立的多 limit 上界并集，拒绝Git/未知语义；支持包级CVSS及来源，包级与全局同时给评分时拒绝歧义；不执行网络请求、包管理器或安装。`update_intelligence.py` 是独立的受信操作命令，对**获准公开包集合**取得 OSV 所有分页和 OpenSSF 固定提交下 malicious/withdrawn/unmergable 的精确包目录。它只下载 JSON 报告，不下载或安装报告中的包；Git blob 哈希不符、目录达到 GitHub 的1000项上限、HTTP失败、未知源许可均拒绝。不能用已截断的生态总目录推导“该包不存在”；只接受固定提交精确路径的官方404。默认无代理且拒绝重定向；操作员显式 `--use-operator-proxy` 可使用其环境代理，HTTPS证书仍验证。单次180秒、96请求、单响应32MiB/总64MiB、最多16个公开坐标；当前仅支持无scope包名。缺分类的MAL保持review，不由收录自动判恶意。成功后原子发布新目录，失败不覆盖旧目录；更新不等于自动批准或调度重扫。

本次固定公开坐标为 npm minimist 0.0.8/1.2.8、flatmap-stream 0.1.1、PyPI packaging 25.0；`public-classifications.json` 仅分类经审查的 MAL-2025-20690。它们只用于官方情报元数据验真及精确匹配，**不代表安装或运行过这些包，也不证明某个真实项目的完整依赖图**。D03 容器测试继续独立使用合成情报。

```sh
PYTHONPATH=services/scanner /path/to/tool-python services/scanner/update_intelligence.py \
  --public-allowlist services/scanner/demo/public-packages.json \
  --classifications services/scanner/demo/public-classifications.json \
  --allow-public-metadata-egress --output /private/new-intelligence-directory
PYTHONPATH=services/scanner /path/to/tool-python \
  tests/integration/supply_scanning/verify_intelligence.py /private/new-intelligence-directory \
  --report /private/official-match.json
```

只在独立的受信更新器/操作员进程联网。禁止传入用户任务中的私有包名单或由任务选择URL。每24h用该命令刷新，C控制器核对新pin后调用 `needs_rescan` 并按自身队列重扫；本任务不安装服务器定时任务、不修改C的队列。48h边界到期必须拒绝，复制文件不续期。保留 provenance.json 中的来源、HTTP回执、原始记录、分类和逐来源许可；准入pin必须由作业外受信台账登记，不能从worker报告自证。OSV字符串severity用固定CVSS库计算基础分，保存原向量/来源；High/Critical阻断，既有高危没有可信治理记录也阻断。OpenSSF恶意/研究/未分类各自处理：精确恶意包含既有版本阻断，研究/未分类为review，不能按“研究”自动清洁。撤回记录保留、不继续匹配。仅凭来源仓库收录无法推导所有条目都恶意。

合成`SYNTHETIC_TEST_DOUBLE`快照只在显式test_mode接受，负例最多unknown，绝不pass。D03演示固定情报时钟2026-11-08单独记录为intelligence_evaluated_at，实际报告created_at/expires_at仍使用真实UTC；该测试时钟只能用于合成情报，不能给官方快照续期。它不是官方数据新鲜度或覆盖证明。

分别计算base/head/candidate完整库存，增量报告added/removed/retained。候选清单独立匹配双情报，新增高危阻断、既有恶意仍阻断、移除后重新计算；情报更新会重新识别retained风险。规则/输入/策略/情报摘要任一变化由`needs_rescan`使旧结果失效，C04权威refs/profile对账负责实际调度；D05不新建另一队列。

## 报告、C04和安全门禁

`d05-report-v1`分别列secret/sast/sca/malicious_package，含输入/绑定/profile/双快照摘要、库存/增量和24h报告时效。secret始终是SEPARATE_D08_RESULT_REQUIRED；不虚构全历史密钥结果。执行、覆盖、风险、清理各自记录；总体partial/unknown或block，NOT_A_PERMIT；候选profile/替身也不能签发pass。高危发现不因另一能力缺失而隐去，缺覆盖同时保留。

`supply.report.validate` 仅供显式合成测试重算，真实控制面禁止调用它解析源码/锁文件。真实通路使用 `validate_native` 核对操作员封存的固定case元数据、输入/绑定/profile/情报摘要和归一化报告，并由daemon观测取得producer与cleanup证明；修改后重算普通SHA不能自证通过。默认来源/清理未证明即拒绝；摘要不是身份认证，无nonce消费或最终ref授权。

C08 的受信操作员可以用 `demo/prepare.py --assignment <0600 私有 JSON>` 打包单个已登记的 PR 候选。私有文件包含 D05 候选输入 `value`、操作员通过官方更新器收集的 `snapshots`、独立核对的双源 `pins`。准备阶段重建完整文件树、计算依赖清单和预期覆盖，拒绝缺 base/PR、过期情报和合成投影。未经批准的规则配置可验证真实执行，但无发现结果仍为 unknown。worker 使用真实时钟。控制器在清理前只核验报告结构和来源，C04 接收时再核对原任务、租约和容器销毁。当前仓库默认规则锁状态仍为 `FIXED_DEMO_NO_GATE_PERMIT`，真实指定候选测试需独立确认的固定规则配置。


`supply.c04.from_d05`是D目录内的候选控制面适配，不修改C服务。复用RuntimeProof的实际daemon观测/销毁、lease/attempt/fence，校验worker envelope packet摘要与原生input摘要（两者不同）、binding/rules/双情报pin，封存原C04九字段Completion。报告仍partial、gate_eligible=false由C04强制，D05不代替D08/C08。真实任务领取、mTLS、持久报告、伪造/跨作业拒绝及撤权ACL已在一次性C04实例逐项验证，结果以本任务证据为准；本地ProofDouble只证明服务内逻辑。

## B04受限固定实验

D目录`demo/`消费现有B04生命周期，不改其配置/准入或`infra/`文件。准入绑定已提交源码、D03固定OID、整个context/tool wheel/规则/镜像摘要及候选技术自查；本次技术评审与修复有单独记录；不生成他人具名签署。共享B04锁、owner/prefix、journal/pause/recovery，org.luojia.scan-task=T-D05；job无控制面凭据或socket。

0.5CPU、256MiB内存/swap、64PIDs、120秒、nofile256、并发1；根/输入只读、UID/GID65532、cap-dropALL/NNP/seccomp、network none；/job8MiB及/tmp16MiB tmpfs。结束由控制面销毁并检查残留；清理失败共享暂停，不绕过或缩减覆盖。沿用D08动态网络/敏感路径探针作为有界无数据正反例。准备仅生成字节，解析与真实Semgrep在受限容器内。服务器先读server-access约定，使用Workbench；具体命令及实际结果见T-D05证据，未运行的不得沿用历史PASS。

Semgrep LGPL-2.1-or-later、cvss LGPL-3.0-or-later、packaging Apache-2.0/BSD-2-Clause、semantic-version BSD；各工具wheel内通知保持随镜像交付。OSV数据按源逐项许可（如GHSA/PyPI的CC-BY4.0），OpenSSF独立Apache-2.0。七条原创规则及profile按负责人明确授权采用MIT，并锁定通知摘要；不扩大为整个仓库的许可决定。上游来源及轮次限制见本任务情报provenance与审查记录，不把无公开公告当作无漏洞证明。
