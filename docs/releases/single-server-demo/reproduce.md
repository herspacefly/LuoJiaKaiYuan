# 另一成员执行：单机演示与维护

本轮只交付核心平台部署；直接使用下方快速部署。后续扩展演练沿用 [B07 手册](../../../infra/operations.md)、[Actions 手册](../../../infra/runner/actions.md)、[备份恢复手册](../../../infra/platform/backup-recovery.md) 与 [C09 手册](../../../services/integration/c09/README.md)，未在本轮重跑。D07 已取消。

## 1. 个人副本与开跑条件

在独立副本取得本任务 PR 的确切提交，运行[交接入口](README.md#接手顺序与精确版本)中的源码/文档检查与 `python3 scripts/tb07_preflight.py check --level integration`。核对本包运行候选、B07 的来源/报告、现场准入与当前可用的原始证据；独立评审在取得本轮复现证据后进行；JSON 中 `done` 或摘要相等不能代替原始证据核验。候选变化先更新本包并重审。

成员提供已通过 B04 基础隔离复核的 Linux/amd64 单服务器和空白演示数据项目；“空白”指新项目/新卷/新临时库，不复用成员真实数据，也不另设部署版本。B07 维护脚本固定使用 `/opt/luojia/b04-platform`、B04 控制器及 `/opt/luojia/b05-demo` 的受审解释器；缺这些条件，由 B 的任务 AI 按原 B04/B07 文档准备，同一源码导出逐项核对，不要求成员补代码。网络桥/IPAM 冲突按[现行网络约定](../../../infra/runner/runtime-network.md)核验。

目标必须有平台专用与作业专用两个 daemon，后者不含平台服务；核对平台、containerd namespace、专用桥、资源余量、空闲运行时和唯一归属。不能在任意开发机执行 `node_preflight.py` 后宣称服务器准入通过。换机仍要实测配置，不照抄历史环境值。

项目服务器访问先读[约定](../../governance/server-access.md)并使用 `workbench connect -i i-bp1cgu6q2xx1uelxxn18`；非必要不用 SSH。运行前在服务器私有终端创建新的 0700 证据目录。下文 `<new-id>` 等参数必须替换，所有输出使用全新路径。传输结果未知时先查启动身份和已有报告，不重复启动套件。

目录命令为 `install -d -m 700 /opt/luojia/a08-evidence-<new-id>`；先确认该路径不存在，再创建，避免复用前次报告。

## 核心平台快速部署（本轮已实测）

从候选 `0aea2ca` 获取完整源码到新目录。以平台目录所有者 UID 1000、Python 3.8+ 和已有平台 Docker 操作权限执行；ECS 使用 B07 的 `platform_python` / `owner_prefix` 方式，系统 Python 3.6 不适用，也不要放宽 B05 私有 venv 权限。确保 `18443` 空闲，新实例使用独立卷，不停止 `8443`。

```bash
python3 infra/platform/manage.py init --https-port 18443
python3 infra/platform/manage.py check
python3 infra/platform/manage.py up
python3 infra/platform/manage.py verify
curl --noproxy '*' --cacert infra/platform/.local/ca.crt https://localhost:18443/api/healthz
```

已有 `.local` 不重复 `init`；日常用 `stop`/`up`/`verify`（保留卷）。若没有锁定镜像，按 B07 使用 `manage.py pull`。下列扩展演练是后续可选维护操作，不是本轮启动步骤。

## 2. 空白核心平台、启停、健康与日志

使用 B07 的 `inspect` 先核对精确原平台。维护演练会短暂停止并最终启动原三个容器；只有确认对象和维护窗口后才执行。B07 负责复制唯一平台配置到新空白项目、随机生成秘密、启动检查、stop/up、真实 DB 行/卷文件的 down/up 保持及精确五卷清理：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_server_rehearsal.py inspect \
  --platform-root /opt/luojia/b04-platform \
  --output /opt/luojia/a08-evidence-<new-id>/before.json
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_server_rehearsal.py rehearse \
  --platform-root /opt/luojia/b04-platform --allow-maintenance-stop \
  --report /opt/luojia/a08-evidence-<new-id>/platform-rehearsal.json
```

正常启动/停止/健康接口为：

```bash
python3 infra/platform/manage.py up
python3 infra/platform/manage.py status
python3 infra/platform/manage.py verify
curl --noproxy '*' --cacert infra/platform/.local/ca.crt https://localhost:8443/api/healthz
python3 infra/platform/manage.py stop
python3 infra/platform/manage.py down
```

以上日常命令仅在已核对为本次目标的根目录运行；`stop/down` 保留卷。新副本初次生成秘密使用 `manage.py init`，随后 `check/pull/up/export-ca/verify`；已有 `.local` 不能再次 init。CA 导出只含公开证书，不跳过 TLS。源码预检与 registry/部署检查是不同类型，真实演练时按 B07 执行完整检查。

日志使用 B07 `logs --platform-root /opt/luojia/b04-platform --tail 100 --output /opt/luojia/a08-evidence-<new-id>/logs.json`，前缀解释器同上。该报告记录摘要及秘密值泄漏检测，不上传原始日志、环境变量或请求头。结束再次 inspect，确认原三个容器 ID、挂载、配置及健康与 before 一致。

## 3. 固定成功、故意失败、拒绝与销毁

先核对部署到固定路径的字节与 package.json 的候选，不能直接在旧导出上运行。原生桥接路径写死 `/opt/luojia/b05-demo`；B/D 维护 AI 按原手册完成源码、Runner 二进制、wheel、镜像和批准记录匹配，不随意换路径、改 workflow 或给宿主便利权限。

```bash
cd /opt/luojia/b05-demo
.local/venv/bin/python infra/runner/actions_suite.py \
  --report .local/run-a08-<new-id>/actions-report.json
```

套件创建临时 Gitea/SQLite、临时仓库和 repo-scoped ephemeral Runner；输入只有套件生成的固定无害内容。成功、故意失败、取消、超时、受控清理失败/暂停/恢复、PR 成功六场景一次执行；未知 SHA 和篡改 workflow 必须在执行前拒绝，不手工上传外部仓库凑反例。

| 观察点 | 接手者必须核对的实际结果 |
| --- | --- |
| 成功 | execution succeeded/退出 0，cleanup clean、residue=false，最终 profile pass |
| 故意失败、超时、取消 | 原生状态与确切 repo/head/workflow/run/job 对应；最终不通过，随后正常销毁 |
| 受控清理失败 | execution 与 cleanup 分开；policy deny，禁止新作业，精确 recover 后无残留 |
| 两项准入反例 | 未执行样例；失败原因明确，正式保护 refs 不因普通绿勾变更 |
| 销毁及身份 | 每作业新容器/tmpfs，第二作业读不到前一标记；临时 Gitea/网络按已保存 ID 和双标签消失，旧 Runner UUID/Token 返回 unregistered runner |

套件退出 0 仅表示所有预期都符合，包括预期红灯，不能写成每个 job 成功。原生 `luojia/ci` 不是本固定套件签发的合并许可。运行时/进程/残留还按 D04 已交付的固定样例证据逐项核对；清理失败保持暂停，不能改报告为 PASS。

## 4. 备份、空白恢复、升级与回退

完整顺序按 B07：关所有 writer → 暂停 Runner/队列/扫描/回调 → 等事务归零 → 维护收据 → 同一 checkpoint 备份 → verify 读回。`tb06_platform_backup.py plan/backup`、`tb06_recovery.py verify/prepare-target/restore`、`tb06_platform_restore.py apply` 的参数直接取原手册。备份包含数据库、Git/附件、配置和单独秘密包；内容及解密钥匙分开受控保管，不作为 T-A08 附件。

恢复只用新项目、新回环端口、新卷、工具刚标记的空目录和一次性 target ID。恢复后核验 SHA/tag/PR/Issue/附件/ACL、旧 Token/Cookie 失效、重启持久化；保持 writer 关闭，执行 B08 sync/verify、全库/registry 对账、干净首写、密钥/大小/多 ref/缺规则/超时/漏装反例。仅 hook 文件存在不算 SC-09 通过。包含 C04 表的恢复当前拒绝，不能跳过该检测。

沿用 B07 的固定升级/回退编排：

```bash
/opt/luojia/b05-demo/.local/venv/bin/python scripts/tb07_upgrade_rehearsal.py \
  --d08-root /opt/luojia/d08-18051ca \
  --report /opt/luojia/a08-evidence-<new-id>/upgrade-rollback.json
```

该 D08 目录仅为 B07 既有适配位置，执行前仍核对实物与准入。自候选 `f9687c0` 起，`--d08-root` 必须是含 `infra/scanner` 的 D08 仓库根，B08 在创建样例前核对 controller、activation 与 manifest 摘要，路径或字节不符即拒绝（`D08_*_DRIFT`），不能改指向扫描器子目录绕过；清理过的候选镜像需按原锁重新取得并校验，不能据历史下载记录假设存在。升级到 28.4.0 只发生在恢复副本；回退把同一旧 checkpoint 恢复另一空白 28.3.0 项目，不让旧镜像连接已迁移数据库。19 组正反例、原平台保持及所有临时对象销毁均须本次新报告；记录单次 RPO/RTO，不宣称自动备份 SLA。

## 5. 凭据注入、轮换和故障维护

`infra/platform/.local` 与 `secrets` 目录 0700、文件 0600；PG/Gitea 使用独立秘密文件，integration 只取自己的数据库密码，worker/job 不取平台、管理、Runner 注册或模型钥匙。C03/C04/C09 的路径和格式沿各服务示例，真实文件只在私有操作面。交接只写路径、角色和公开 CA 指纹，不附整份 `.local`、Cookie、备份或临时工作区。

怀疑泄漏先停相应入口、保留脱敏关联和最小审计。操作者通过 Gitea 正式 Token/SSH key/账号管理接口撤销并重新注入获准消费者，验证旧凭据拒绝、新凭据仅有原 scope；当前维护代理不开放管理写接口，由 B 在已授权控制面处理，不为轮换放宽代理。数据库密码、Gitea 加密/内部/JWT 密钥不能靠改 `.local` 或重新 init 原地轮换；须维护窗口、一致备份、匹配服务端变更与恢复方案。没有通用一键轮换工具，不承诺在线无损轮换；不丢弃旧数据救急。

健康/TLS 错误先停写并查本项目日志；端口冲突先识别归属；工具/规则/情报缺失、过期、未知和清理失败均拒绝。固定脚本按原手册检查 daemon 和精确标签；强杀/掉电后先盘点预留报告与对象，再用原 recover，不盲目重放、广泛 prune 或删除平台卷。升级失败保持副本停止；只使用同一 checkpoint 新建回退目标。

## 6. 举报、处置与申诉

现役未启用 C09；不要把维护平台的 403 当作举报成功。其已交付范围是登记的私有个人临时库、独立托管账号和直接协作者。真实复现使用 [C09 完整组合工具](../../../services/integration/c09/README.md#演示及验证)，复用其锁文件、独立 integration 数据库、OAuth/CSRF、0600 policy 与同机执行锁；命令、回退和迁移以原手册为准，不直写 Gitea 表。

举报入口 `/platform/api/v1/abuse/ui`；A 在 `/platform/api/v1/abuse/ui/cases` 人工判断 confirmed_abuse，另一无冲突 D 核对证据/快照/策略；控制器通过 `Service.capture/execute` 执行，浏览器无管理凭据或执行路由。所有 Web/HTTP/SSH/API/raw/archive 等开放入口实际拒绝才可 restricted；部分失败保持 restricting 并记录，不能自动删库或由 AI 封禁。

原所有者从 `/platform/api/v1/abuse/ui/appeals` 申诉，由符合回避要求的人复核；恢复只取原 ACL 与当前授权上限交集，逐入口核验，不直接改回可见性冒充恢复。私库不可探测、举报者只能看本人最小状态、撤权后不可读任务/报告。C09 审计/保留规则及代码回退与分发恢复的区别均见原手册。

## 7. 提交复现证据并交审

保存本次环境/操作者、源码 SHA/配置/镜像/规则/双情报版本、身份角色、repo/head/base/candidate/run/job、实际命令/退出码、预期与实际、正反例、执行与销毁及原平台前后指纹。只将脱敏报告提交 `docs/acceptance/evidence/T-A08/`，并记录私有原件摘要/来源；临时密码、源码工作区和备份不作为交付附件。报告须能区分真实集成、协议替身和文档核验。

非作者审阅确切源码与本次证据后，由 A 对照 AC-RELEASE 签署本轮范围；D07 取消不等于综合审计通过。证据不足时保持未验收，不标 Done。没有要求成员补代码、购买服务或新增部署路线。若必需项失败，任务 AI 在授权范围内修复；跨模块未获授权则给复现/可应用补丁与文件清单，相关维护 AI 实施后回归。
