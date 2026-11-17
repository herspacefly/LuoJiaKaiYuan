# ADR-0001：平台候选基线与受控实验决策稿

- 初稿：2026-10-29；T-A03 收敛：**2026-11-07，Asia/Shanghai**，版本 a03-baseline-v0.1-draft。
- 状态：**候选文档W1 Done，负责人已接受并授权合并；B02三组件受控本机基线已确定并验证，见[ADR-0003](0003-b02-controlled-baseline.md)；完整产品/接口/领域采用未冻结**。见[本次确认](../acceptance/evidence/T-A03/user-confirmation.md)。
- A 张宇翔（herspacefly）协调；B 周子哲（qwqwq397）、C 林钰桐（PYbCu）、D 汪梦琪（JJLR7）评审各自领域。AI 整理提议，不代签成员决定。
- 安全优先级沿用 [ADR-0002](0002-code-security-baseline.md)；本稿不放宽 P0、不修改 C 的正式契约或 D 的规则。

## 目标和本轮边界

完整产品目标仍为全面复刻 GitHub，商业模型 API 分阶段承接 Copilot。首个 30 天阶段仅交付可维护的协作基础和全部 P0 安全闭环，不包含完整 Copilot、Pages、Gist、Discussions、Codespaces、Marketplace 或支付。保留原生 Git/账号/UI，以正式接口扩展；不从零实现 Git、身份或数据库。

T-A03 本次只交 W1 决策草案、Schema/示例和静态证据。确认本候选只允许在 A05 实际通过后按执行矩阵准备受控实验，不能据此开放用户写入、运行未隔离作业或宣称安全通过。该 W1 快照当时尚无应用、Compose、运行依赖锁和目标平台；B02 后续实测见 ADR-0003；[证据及复跑入口](../acceptance/evidence/T-A03/README.md)将本地检查与后续 NOT_RUN 分开。

## 方案比较与推荐

| 方案 | 收益 | 运行、成本与维护取舍 | 本稿提议 |
| --- | --- | --- | --- |
| Gitea 社区版 + PostgreSQL + 独立扩展 | 复用 Git/账号/组织/PR/Issue，保留原生 UI；B/C/D 已有相应设计 | 必须自证接收/最终 ref、可信来源和 Runner 隔离；升级需复验，不能靠同名状态绿勾 | 推荐进入受控实验，关键扩展点失败则停止相关实现 |
| GitLab Self-Managed | 集中的仓库与 DevOps 组件，官方提供容器部署路径 | 官方资源要求按负载区分；仍需独立执行区、权限/许可功能核对和恢复演练，不能假设免费版自动满足全部门禁。未做等深度版本/镜像/安全预算验证 | 保留成熟备选；C07 失败后另提 ADR 比较，不自动迁移或购买付费功能 |
| 自研 Git/账号平台 | 可控界面和协议 | 身份、Git、权限和恢复维护成本不适合本轮，且违背项目边界 | 排除 |

GitLab 比较依据：[官方运行要求](https://docs.gitlab.com/install/requirements/)、[容器部署](https://docs.gitlab.com/install/docker/)。资源和维护判断是本项目设计推断，非性能实测。Kubernetes、Redis/Celery 不在首轮：先用 Compose 与 PostgreSQL 持久任务表；若原子领取/幂等/恢复或容量实验不满足，再按新 ADR 评估中间件。

## 推荐组件、版本与替代

以下为 **2026-11-07 核对的精确实验候选**，不是安装清单或完整依赖锁。B/D 原始来源与本轮复核元数据见 [sources.json](../acceptance/evidence/T-A03/sources.json)；部署日重新核对滚动来源。所有镜像/二进制摘要仍为 null，运行兼容均 NOT_RUN。

| 层 | 推荐候选 | 理由与替代 | 许可、安全及落地约束 |
| --- | --- | --- | --- |
| Git/账号 | Gitea **28.3.0 rootless** | 接收 B01 提议，内置身份 + OAuth2；1.25 仅是旧矩阵调研线 | MIT；28.3 含 scope/账号关联/工件修复，28.0 出口语义迁移需复验。分离 /var/lib/gitea 与 /etc/gitea，不把 rootless 当完整隔离证明 |
| 持久化 | PostgreSQL **17.11** | Gitea 与 integration 独立库/账号；SQLite 仅一次性验证备选 | PostgreSQL License；17 主线支持至 2029-11-08，部署前再审安全公告；不直读写 Gitea 内部表 |
| 代理 | Caddy **2.11.9**，无第三方插件 | TLS/反代配置较少；Nginx 备选未做等深度版本复核 | Apache-2.0；补丁含安全/回归修复；账号限流仍由 C 协调，不假设默认支持 |
| 编排/宿主 | Linux Engine **29.9.3**、Compose **5.7.0**；Ubuntu **24.04 LTS** amd64 | 接受 B01 单平台节点候选，不引入 Kubernetes | 顶层 Apache-2.0，Desktop 单独条款；29.9.3 含安全修复。本机历史 29.9.2/v5.6.1 查询不证明候选可用 |
| CI 控制 | Gitea Runner **5.0.0** | B04/B05 后续实验候选；旧称 act_runner 不作版本锁 | MIT；Git ≥2.34.1，runs-on/变量迁移需核。禁止 job daemon/socket、host label、特权和任意挂载便利通道 |
| 集成运行时 | Python **3.12.16** + FastAPI **0.162.0** + Uvicorn **0.54.0** | C01 未选框架版本，本稿补候选；PyPI 要求 Python ≥3.10；复用 OpenAPI/Schema。Django 等成熟框架保留备选，替换需 C 的理由及兼容验证 | Python PSF、FastAPI MIT、Uvicorn BSD-3-Clause；元数据兼容不等于启动成功。本机 Python 3.12.3 仅运行静态检查 |
| OAuth / DB 库 | Authlib **1.9.5**、Psycopg **3.3.8** | 成熟授权码/PKCE 和 PG 驱动候选，不自造协议/密码库 | BSD-3-Clause / LGPL-3.0-only；C03/C04 解锁后锁全量传递依赖（含 Starlette/Pydantic/密码库/libpq）、哈希及公告，再测；本轮不安装 |
| secret | Gitleaks **v8.30.1** | D01 七类上游规则与全历史/增量设计；不在线验证凭据 | MIT；受控配置摘要、保留通知；仓库 ignore/基线不降低强制规则，不代替 SAST/SCA |
| SAST | Semgrep CE **v1.184.0** | Python/JS/TS 七组原创规则设计；不承诺商业跨文件能力 | 引擎 LGPL-2.1；公共规则另受 Rules License，不采用 auto/p/default/Pro。T-D05七条原创规则/profile已按负责人PR #30指令采用MIT，仅固定演示；[通知/实测](../acceptance/evidence/T-D05/review.md) |
| SCA / 恶意包 | OSV-Scanner **v2.7.0**；OpenSSF 快照 **e39cb5053ace9f276ccacd176f12cd7e3d1330e3** | npm package-lock v2/v3；含来源/目标环境/传递完整性声明的扁平精确 PyPI 清单 | 程序 Apache-2.0；漏洞数据逐源许可，恶意包独立分类。本元信息不是生产情报镜像或新鲜度证明 |
| AI | 可替换商业 API 适配层；**默认禁用、批准预算为 0** | D01 供应商比较仅是 P1 输入，A07 选择后核地区/账号/合同/模型/外发 | 本稿不选供应商，不把示例价格当批准费用；模型无执行工具，只给建议，不签安全通过 |

Python、Web 框架和库是本稿新增提议，尚无 C 的采用决定；PyPI 和 Python 官方元数据仅证明发布及声明的运行时要求。安全公告抽查不证明无漏洞；B02/C03/D05/D08 冻结安装物前须重新审发布/安全公告、全量传递依赖、SBOM、签名和架构摘要。未知安装物不进入部署锁，不用 latest/nightly、不自动换镜像站或关闭 TLS。

## 三份输入的真实交付与差距

本轮基线 bdb3ba6efe06460266606587cec625a975ba7822；API 和本地祖先关系见 [dependency-facts.json](../acceptance/evidence/T-A03/dependency-facts.json)。source_commit 指交接被检查版本；Squash merge SHA 用于核对集成，不能要求原分支 SHA 必为祖先。

| 输入 | PR / 合入 SHA / 交接 source_commit | 已交付 | 仍待处理 |
| --- | --- | --- | --- | --- |
| [B01](../planning/ai-handoffs/T-B01/handoff.json) b01-design-v0.1 | #5 / d9539f7 / 9b83f5e | 6组件、资源/端口/一致备份、21写入口、15实验设计、静态报告 | 用户豁免的是 B01 W1 独立 review；A/C/D 核心采用与资源验证未自动通过 |
| [C01](../planning/ai-handoffs/T-C01/handoff.json) c01-contract-v1-draft.1 | #6 / d0c167f / e9c759d | OpenAPI3.1、24 Schema定义、32示例、身份/事件/任务/租约/错误 | 用户确认 W1；B/D 基础冻结记录未提供；接收/最终ref未实现 |
| [D01](../planning/ai-handoffs/T-D01/handoff.json) d01-design-v0.1-draft | #7 / 2216a3d / 3cae401 | secret/SAST/SCA/恶意包、规则/语言/生态/时效、AI外发及预算设计 | 用户确认 W1；A/B/C 采用意见未提供，规则/二进制/生产情报和吞吐未验 |

三项均由各自用户确认记录接受 W1，可作为 A03 输入，不能由 acceptance_ready=true 推导真实集成。API 当前 #5 仅有机器人 COMMENTED，#6/#7 reviews 为空；不补写具名批准。

## 需要协调的接口和预算

下表只给出本稿的**推荐实验起始值**，不修改 C/D 文件；C 维护唯一机器契约。差异未消除、评审未齐前不冻结也不接真实 worker。

| ID | 输入差异或缺口 | 推荐与失败行为 | 冻结/验证对象 |
| --- | --- | --- | --- |
| GAP-01 | C扫描attempt300s；D120s；B槽2vCPU/4GiB，D2vCPU/2GiB/4GiB临时盘 | 提议120s/2GiB/4GiB起点，并发1；排队/传输/销毁计入总截止，续租不延长。C总600s/最多3attempt是上界，不承诺三次均可运行满额 | B/D压测及配额；C对齐deadline/错误，再审新draft |
| GAP-02 | C AI8192/2048Token、读取256KiB；D8000/2000、diff32KiB | 提议总输入8000/输出2000、批准diff≤32KiB/≤20路径；读取与外发上限分开。默认禁用，批准预算0，不影响P0 | C/D在A07选P1后对齐provider/tokenizer/条款/计费 |
| GAP-03 | C Report无kind且全部要求双情报；D单能力kind=secret/sast/sca，双情报仅属sca | C起草带kind的新draft/按能力区分要求；secret/sast不伪造SCA情报。聚合门禁仍须三类齐备，不新增公开task kind | C主笔、D审报告，消费者/示例同步；当前v1未冻结 |
| GAP-04 | C intelligence仅updated_at；D区分source_checked/source_modified/fetched/expires | C补源时间/校验/获取时间及快照类型语义，不用fetched_at洗新鲜度。报告24h、情报48h、许可60s沿用，到点失效，绑定变化立即失效 | C/D收敛唯一Schema；B给可信时钟/出口/缓存证据 |
| GAP-05 | D lease_nonce与C lease_id/fence命名不同，D扩展字段不在C Schema | C lease_id/attempt/fence为规范权威，D适配分配台账；profile/input/output/tool/rule/intelligence逐项对齐，不机械当同义 | C/D审新draft的字段/错误/兼容，不另建API |
| GAP-06 | B接收4路上限，同步secret仅1槽；10s含排队，512MiB/50000对象未压测 | 并发上限非吞吐承诺；保留10s、blob>104857600拒整次、账号并发2，排队超时拒收。128MiB pack/2GiB quarantine/库10GiB/进程20s仅附加提议 | B/D在C07/B08按HTTP/SSH冷热启动、最大/超量及并发冻结 |

这些是草稿之间的收敛项，不是擅改他人实现。原文、目标文件与解除条件见[差距清单](../acceptance/evidence/T-A03/reconciliation.json)；本次仅交接口方案，后续由维护者 AI 修改唯一契约/适配/检查，不要求成员手写代码。

## 资源、成本、工时与日期

沿 B01 假设：4协作者、20活跃库、Git40GiB；平台 **4vCPU/8GiB/160GiB**，独立执行节点 **8vCPU/16GiB/160GiB**，备份 **500GiB**，恢复临时节点另需4vCPU/8GiB。合计12vCPU/24GiB/320GiB活跃盘，不把本机约7.62GiB历史快照当可承载，也不把容器分网当独立执行区。实际服务器/域名/数据盘/网络/成员本机清单未提供。

租赁规划占位平台200–400、执行400–800、备份50–150元/月，合计650–1350元；非报价/采购批准，域名/流量/恢复节点/API另计。校园设备可免租赁但维护/电力/备份非零。日巡检10min、周读回1h、月恢复2h是B的维护假设。建议日备份、RPO≤24h、RTO≤2h，待负责人确认并由B06实测；停写须覆盖HTTP/SSH/后台写者。

静态汇总保持 **37任务 / 50人日**：A6.5、B12.5、C14.5、D16.5；P1仅C05=1、D06=1.5、D10=1，共3.5人日。暂缓P1后46.5人日，另有A09全员2天缓冲，不当作A单角色2人日或重复加到50。本次A03结项后8项W1 Done估计8.5人日，余41.5（暂缓P1余38）；这是任务估计，非实际消耗。原估计已含相称评审；B另提的评审/返工是估计，不要求A05另收容量表。

截至2026-11-08，W1计划退出日11-04已过，A03 W1已获负责人接受，A05文档复核已完成，PR #11已合入。11-27及[里程碑](../planning/milestones.md)仅供参考；用户已取消强制容量/排期/额外签署，不再列作未完成。后续仍需满足实际技术条件。

## 关键能力实验与停止条件

仅设计，**全部 NOT_RUN**。操作从未来真实配置/固定版本生成，不编造Compose/扫描启动命令。正向/故障/越权判据见[实验清单](../acceptance/evidence/T-A03/experiments.json)，复用B01 E01–E15和C/D场景，保留原SC编号。

1. A03确认、A05实际通过后，B02锁官方来源/架构digest并部署受控平台；B04先以受审无仓库代码探针证明独立执行、网络/挂载/资源/销毁，D复核。未通过不运行扫描/CI。
2. C07以前述平台/隔离、C01新draft、D03无害固定对象为前置，验证首写、HTTPS/SSH/Web/API/merge和其他开放入口、伪同名状态、管理员改规则、head/base竞态、许可重放/过期和最终ref原子控制；拒绝时整组正式refs不变，升级/重同步后重验。
3. 工具/规则和双情报逐类验真；缺失/失败/过期/不支持/解析或覆盖缺口不放行。最大合法与超过1单位反例都需真实证据，普通workflow成功不替代可信台账。
4. B05/D04/C08补全Token/fork/缓存产物残留和可信合并；B06/B07空白恢复并复验ACL/签名/策略、禁用旧许可。全部P0通过后按A07/A08评审。

扩展点不能控制某路径则关闭；无法证明首写/最终ref/可信来源则停止对应完整集成、记录BLOCKED并另评成熟平台。不得用异步webhook、容器标签、签名字段文本或误报例外代替确定性前提。

## 集中待决项

| ID | 具体决定 | 决定者与当前记录 | 影响 |
| --- | --- | --- | --- |
| DEC-01 | 接受本稿Gitea/PG/Caddy/Compose/Runner及Python/FastAPI为受控实验候选，失败停止并另提ADR | 负责人已接受W1候选资料；正式采用决定pending | 供后续版本采用/受控实验准备，不再阻本次W1文档Done |
| DEC-02 | 首批语言/生态、原创规则分发许可、三类扫描及独立恶意包情报范围 | A/D，B/C参与；D05固定演示与原创规则MIT决定见[本轮记录](../acceptance/evidence/T-D05/review.md)，未冒签领域意见 | 本轮固定受审范围已供证，生产/全语言与正式合并门禁不由此冻结 |
| DEC-03 | 提供平台/独立执行/备份资源，确认成本边界及日备份RPO≤24h/RTO≤2h | A/B；pending | 阻真实部署/隔离/恢复，无本轮购买 |
| DEC-04 | 明确新draft SHA上关闭GAP-01/03/04/05/06，取得B/C/D领域结论和非作者评审 | qwqwq397/PYbCu/JJLR7；pending | 阻接口冻结/真实联调，不阻本次W1文档Done |
| DEC-05 | 强制容量、排期及额外签署 | 2026-11-08用户取消 | 不再作为未完成项或实施门槛 |
| DEC-06 | A07后是否选择P1、供应商/地区/条款/外发范围/预算 | A/D；pending，默认禁用 | **仅阻P1，不阻P0候选确认** |

W1接收记录：**2026-11-08负责人明确要求结束A03并授权AI合并，候选资料作为A05输入接受，本任务W1记Done**，见[负责人确认](../acceptance/evidence/T-A03/user-confirmation.md)。本任务独立评审完成条件由当前用户指令豁免，不移用B/C/D旧确认，也不伪造其具体领域批准。上表DEC/GAP是后续正式采用/资源/许可/接口冻结的待决输入，不再阻本次候选文档结项；后续核心基线改变用新ADR。
