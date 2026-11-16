# T-D05 SAST 与供应链候选实现

版本 `d05-supply-v1`。本轮只接 D03 固定受审无害输入；未知上传、任意工作流、生产门禁不属于本实现的准入范围。原 D08 secret 适配不变。当前候选规则/许可和 B/C 领域、独立评审尚未冻结；进度及真实状态以 [交接](../../docs/planning/ai-handoffs/T-D05/handoff.json) 与 [证据](../../docs/acceptance/evidence/T-D05/README.md)为准。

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

SAST支持 `.py/.js/.jsx/.ts/.tsx`，七条原创有限模式：SQL拼接、shell=True/exec、路径拼接、innerHTML。`sast-v1.json`仅含项目原创模式，无auto/p/default/Pro/公共规则包；规则ID及严重性High由平台映射，不拿Semgrep ERROR当CVSS。固定参数关闭metrics/version/nosem/gitignore，隔离HOME和工作目录；只提取源码，仓库ignore/配置/工作流不会进入工具目录。核对工具JSON的版本、errors、paths.scanned/skipped与逐文件覆盖，缺一即拒绝。无适用源码也须完整可信清单才能解释；其他语言显示unsupported，不称全语言安全。规则只是具体语法模式，无跨文件/框架/通用污点能力承诺。

npm只支持package-lock v2/v3的完整packages、精确版本与公共registry来源，保留scope、嵌套安装位置、direct/transitive/optional/peer/dev边，校验Node查找位置和npm版本约束；缺边、不支持来源/别名/workspace/Git/URL均为gap。package.json存在时必须和锁根依赖一致；无根的D03微型样例由可信控制面补direct声明。PyPI只支持完整扁平requirements.txt，每行name==精确版本，不支持range/extra/marker/include/URL等。控制面为每份PyPI清单提供`{complete:true,source,environment,manifest_sha256,direct}`；不能把手写直接依赖列表冒称传递完整。报告明确PyPI只保留direct边与完整库存，不编造传递关系。私有同名包不会匹配公开情报，当前profile将其标为未覆盖。

## 情报和依赖审查

漏洞与恶意包为两个独立`d05-intelligence-v1`快照；精确键包含生态、注册表来源、规范化名称和版本。每个快照绑定origin/revision/source_modified_at/source_checked_at/fetched_at/expires_at、覆盖集合、原记录摘要、撤回/分类及原CVSS。源检查每24小时、48小时到点失效，报告24小时；未来时间、缺源/缺覆盖、摘要错误、未知/冲突评分均不放行。pin、上游验真及当前时间来自控制面，不能从用户报告回填；复制文件或更新fetched_at不刷新source_checked_at。

`supply.collector`提供OSV完整分页和离线投影，支持明确版本与受限OSV SEMVER/PyPI ECOSYSTEM事件范围，拒绝Git/未知语义；不执行网络请求、包管理器或安装。受信更新器须对**获准公开包集合**取得所有分页/完整OpenSSF包记录及校验回执，单独分发只读快照。OSV字符串severity用固定CVSS库计算基础分，保存原向量/来源；High/Critical阻断，既有高危没有可信治理记录也阻断。OpenSSF恶意/研究/未分类各自处理：精确恶意包含既有版本阻断，研究/未分类为review，不能按“研究”自动清洁。撤回记录保留、不继续匹配。仅凭来源仓库收录无法推导所有条目都恶意。

合成`SYNTHETIC_TEST_DOUBLE`快照只在显式test_mode接受，负例最多unknown，绝不pass。D03演示固定情报时钟2026-11-08单独记录为intelligence_evaluated_at，实际报告created_at/expires_at仍使用真实UTC；该测试时钟只能用于合成情报，不能给官方快照续期。它不是官方数据新鲜度或覆盖证明。

分别计算base/head/candidate完整库存，增量报告added/removed/retained。候选清单独立匹配双情报，新增高危阻断、既有恶意仍阻断、移除后重新计算；情报更新会重新识别retained风险。规则/输入/策略/情报摘要任一变化由`needs_rescan`使旧结果失效，C04权威refs/profile对账负责实际调度；D05不新建另一队列。

## 报告、C04和安全门禁

`d05-report-v1`分别列secret/sast/sca/malicious_package，含输入/绑定/profile/双快照摘要、库存/增量和24h报告时效。secret始终是SEPARATE_D08_RESULT_REQUIRED；不虚构全历史密钥结果。执行、覆盖、风险、清理各自记录；总体partial/unknown或block，NOT_A_PERMIT；候选profile/替身也不能签发pass。高危发现不因另一能力缺失而隐去，缺覆盖同时保留。

`supply.report.validate`接受来自**独立当前任务台账**的精确绑定、输入、profile/情报pin、受信执行的归一化SAST证明、producer和cleanup确认，再重算报告语义；修改后重算普通SHA仍不能伪造通过。默认来源/清理未证明即拒绝；摘要不是身份认证，无nonce消费或最终ref授权。

`supply.c04.from_d05`是D目录内的候选控制面适配，不修改C服务。复用RuntimeProof的实际daemon观测/销毁、lease/attempt/fence，校验worker envelope packet摘要与原生input摘要（两者不同）、binding/rules/双情报pin，封存原C04九字段Completion。报告仍partial、gate_eligible=false由C04强制，D05不代替D08/C08。真实任务领取、mTLS、撤权/ACL以及领域复核必须另留证；本地ProofDouble不代表这些通过。

## B04受限固定实验

D目录`demo/`消费现有B04生命周期，不改其配置/准入或`infra/`文件。准入绑定已提交源码、D03固定OID、整个context/tool wheel/规则/镜像摘要及候选技术自查；最终独立评审仍pending。共享B04锁、owner/prefix、journal/pause/recovery，org.luojia.scan-task=T-D05；job无控制面凭据或socket。

0.5CPU、256MiB内存/swap、64PIDs、120秒、nofile256、并发1；根/输入只读、UID/GID65532、cap-dropALL/NNP/seccomp、network none；/job8MiB及/tmp16MiB tmpfs。结束由控制面销毁并检查残留；清理失败共享暂停，不绕过或缩减覆盖。沿用D08动态网络/敏感路径探针作为有界无数据正反例。准备仅生成字节，解析与真实Semgrep在受限容器内。服务器先读server-access约定，使用Workbench；具体命令及实际结果见T-D05证据，未运行的不得沿用历史PASS。

Semgrep LGPL-2.1-or-later、cvss LGPL-3.0-or-later、packaging Apache-2.0/BSD-2-Clause、semantic-version BSD；各工具wheel内通知保持随镜像交付。OSV数据按源逐项许可（如GHSA/PyPI的CC-BY4.0），OpenSSF独立Apache-2.0。原创规则分发许可待A确认。上游来源及轮次限制见证据sources.json，不把无公开公告当作无漏洞证明。
