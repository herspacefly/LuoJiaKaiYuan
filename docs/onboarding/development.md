# 新成员开发环境指南

适用阶段：W1 文档工作可立即进行；W2 起的应用环境等 B 完成真实配置后再启用。当前仓库没有 Compose、应用入口或依赖锁文件，**没有可运行的业务服务**。

## 第一次加入（约 30–60 分钟）

1. 安装 [Git](https://git-scm.com/downloads/) 和 [VS Code（Windows 官方指南）](https://code.visualstudio.com/docs/setup/windows) 或熟悉的 Markdown 编辑器。当前负责人使用 WSL2 Ubuntu；用 VS Code 的 WSL 窗口打开仓库，集成终端使用 Linux shell。其他成员按自己的操作系统操作，本周读写文档不依赖 Docker。
2. 从负责人取得获准的 clone 地址和当前集成基线。每位成员使用自己的独立工作副本；在该副本中核对 `origin` 的 fetch/push 均指向 `herspacefly/LuoJiaKaiYuan`。环境历史快照见[环境与文档复核](../acceptance/environment-review-2026-10-31.md)，不能代替本机检查。

```bash
cd <repository-root>
git --version
git status --short --branch
git log -1 --oneline
```

预期：可显示 Git 版本、当前分支和最新提交。2026-10-31 修改前最新短 SHA 为 `1ba6fd0`；它和历史报告的 `5a20cfb` 都只是检查快照，不要求重置到这些提交。已有改动先核对，不运行清理/重置命令。

3. 仅为本仓库配置个人提交身份（以下占位值先替换；邮箱按本人隐私选择）。

```bash
git config --local user.name 'YOUR_NAME'
git config --local user.email 'YOUR_EMAIL'
```

4. 打开 `README.md` 和 `docs/README.md`。VS Code 用 `Ctrl+Shift+V` 预览 Markdown。Mermaid 图可用支持 Mermaid 的预览器阅读；不支持时查看图后的组件和数据流说明。无需为读文档安装业务依赖。
5. 读 `AGENTS.md` → [代码安全方案](../security/code-security-plan.md)和[攻击场景验收](../acceptance/security-cases.md) → team → backlog → criteria，按已确认分工和任务状态继续。A 审阅整体；B 读取已完成的 [T-B01 交接](../planning/ai-handoffs/T-B01/handoff.json)，A03/A05 后进入 B02；C 从 T-C01 设计可信结果/最终合并/举报契约；D 从 T-D01 设计三类扫描/情报/正负样例。商业大模型 API 的 AI 工作在 P0 安全基线之后进行。
6. 在本人独立 clone 中核对 origin 为 herspacefly/LuoJiaKaiYuan，从当前集成基线 `ZhiXieYunShu(Zhang)` 建唯一任务分支；检查后 AI 可正常推自己的任务分支并提交 PR，未完成联调用 Draft；普通纯文档按 workflow 自动推默认分支，代码/配置/重要架构与混合改动走任务分支 PR，不向 `MVP` 提交或强推。已有未跟踪文件不顺手全部提交，见[workflow](../governance/workflow.md)。

## 本周文档自查

```bash
git status --short --branch
git diff --check
git diff --stat
git ls-files --others --exclude-standard
```

`git diff` 默认不包含未跟踪文件，所以要按最后一条列出的新增文件逐一预览：链接可打开、引用 ID 存在、状态没有把计划写成现状、命令占位值有说明。模板成对修改，确保 `.github` 与 `.gitea` 对应内容一致。按 [证据模板](../acceptance/evidence-template.md) 记录检查和未运行项。

W1 上手完成条件：能找到本人目录、认领一个无依赖文档任务、说明输入/交付物/验收、打开功能矩阵和架构、按模板准备一个本地可评审改动。无需启动数据库或调用商业模型。

## 后续应用开发准备（先核验，不要求提前安装依赖）

| 角色 | 后续工具 | 现在做什么 | 进入实施的条件 |
| --- | --- | --- | --- |
| B 平台 | Docker Engine/Desktop + Compose 插件；可用的独立 VM | 读取已完成 B01 的候选与预算，明确目标资源和磁盘；Docker 查询通过仍需区分候选版本 | A03/A05 通过；B02 提交真实 Compose、版本及配置说明 |
| C 集成 | 与选定框架匹配的运行时、包管理器 | 在 C01 记录候选版本和锁文件方案 | 不先全局装一套未经确认的业务依赖 |
| D AI/扫描 | 候选工具镜像和隔离执行环境 | 在 D01 比较兼容、许可、样例和资源 | P0 的 D05/D08 满足隔离条件；P1 的 D06 另需模型配置和发送范围确认 |
| A 文档/验收 | Git、编辑器、浏览器 | 维护入口、任务和证据 | 负责人的本地文档环境已足够 |

Windows 容器开发建议阅读 [Docker Desktop Windows 要求](https://docs.docker.com/desktop/setup/install/windows-install/)、[Compose 安装方式](https://docs.docker.com/compose/install/) 和 [WSL 官方指南](https://learn.microsoft.com/en-us/windows/wsl/install)。按官方安装器配置 WSL2/虚拟化；涉及重启时先保存工作。Linux 使用官方 Engine/Compose 插件方案。Docker Desktop 自带 Compose，不另装旧的 `docker-compose` 工具。

工具可执行后核对（以下不启动容器；Engine 检查需 Docker Desktop 已由操作者启动）：

```bash
docker --version
docker compose version
# 启动自己的 Docker Desktop 后才检查 Engine 连接：
docker version
```

预期：前两条显示版本；最后一条 Client 和 Server 均可达。若只显示 Client，先按官方步骤启动/修复本机 Engine，不因没有本项目 Compose 就随意启动历史服务。

### 环境快照与 Docker 恢复

2026-10-29 Windows 历史记录：Git `2.53.0.windows.1`、PowerShell `7.6.5`、Docker CLI `29.9.2`、Compose `v5.6.1`、Python `3.13.9`、Node `v24.18.1`。这些值不代表当前 WSL，也不是项目支持矩阵。

2026-10-31 当前会话只读复核：

| 检查对象 | 实际结果 | 判定 |
| --- | --- | --- |
| WSL / 发行版 | WSL `2.7.11.0`；`Ubuntu-24.04` Running、Version 2；Ubuntu `24.04.4 LTS` | WSL 可用 |
| Git / Go | Git `2.43.0`；Go `go1.27.3 linux/amd64` | 命令可调用，未验证应用构建 |
| Node / npm | Node `v22.23.2`；npm `10.9.8` | 命令可调用，未验证前端兼容 |
| Docker CLI / Compose | 初查两条命令报 I/O 错误；同轮复查 Docker `29.9.2`、Compose `v5.6.1`，退出 0 | 复查 PASS，仅工具版本 |
| Desktop 后端 / Engine | 初查 Stopped；复查 Running，Desktop `4.97.0`，Engine `29.9.2` Client/Server 均可达 | 复查 PASS，非本次启动；未运行容器 |
| 资源 | 当前可见内存约 7.6 GiB、swap 2 GiB；Linux 文件系统可用约 942 GiB | 快照，不等于平台/执行区容量验收 |

`/usr/bin/docker` 是指向 `/mnt/wsl/docker-desktop/cli-tools/usr/bin/docker` 的软链接，初查目标文件元数据可读但执行失败。后续复查两条 CLI 命令及 Engine 查询均成功，Desktop 后端变为 Running；本次没有执行启动、重启或修复，状态变化原因未确认，不能把它归因于文档修改。已验证 Engine 连接，未运行容器。详细证据见[环境与文档复核记录](../acceptance/environment-review-2026-10-31.md)。

上述为历史成功。2026-11-06 T-B01 初查时 CLI/Compose 不可用，用户随后启动 Docker；本轮复查 CLI/Compose/Engine 均已可达，见下方新快照。以下恢复步骤仅供故障复发时使用；本次 AI 未执行启停或设置修改：

1. 保存当前工作，先核对 Docker Desktop 是否配置了自动恢复其他项目容器；如有会自动启动的工作负载，先协调其所有者，避免误启动。
2. 打开 Docker Desktop，检查 Linux containers 模式、WSL2 引擎，以及 Settings → Resources → WSL Integration 中的 `Ubuntu-24.04` 集成。依据 [Docker WSL 指南](https://docs.docker.com/desktop/features/wsl/)。只使用现有 Desktop 路径，不为绕开错误另装第二套 Engine 或复制二进制。
3. 在 Ubuntu 终端依次执行 `docker --version`、`docker compose version`、`docker version`。预期前两条成功显示版本，第三条 Client/Server 都可达；此时仅能判容器工具链就绪，不能判平台通过。
4. 若仍报 I/O 错误，记录失败步骤，使用 [Docker Desktop 故障排查](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/) 检查状态和日志。重启 Desktop、WSL 会影响其他工作负载，先保存工作并确认影响；不执行 factory reset、数据清理或重装来试错，不直接替换系统软链接。
5. 工具链恢复后，另按已确认的部署任务验证可信镜像、卷权限、网络和持久化。当前没有 Compose 文件，不执行 `compose up`。

使用 Linux 工具链时，仓库保存在 WSL 文件系统符合 [Microsoft 文件系统建议](https://learn.microsoft.com/en-us/windows/wsl/filesystems)。VS Code、终端、Git 应指向同一副本；不要在 Windows 另一个目录完成修改后误以为已同步。

### T-B01 只读快照与静态复跑（2026-11-06）

本次 [environment.json](../acceptance/evidence/T-B01/environment.json) 为当前 WSL 观察，`previous_snapshots` 保留初查 CLI/Compose 退出 1 的原始快照。系统为 Ubuntu 24.04.4 / WSL2 Linux 6.18.33.2，12 个可见 CPU，内存约 7.62 GiB / swap 2 GiB；Git 2.43.0、Python 3.12.3、环境已有 jsonschema 4.10.3。本轮没有安装依赖。用户启动 Docker 后，CLI `29.9.2`、Compose `v5.6.1` 与 Engine `29.9.2` Client/Server 查询均退出 0，Desktop `4.97.0`；容器运行仍 NOT_RUN。当前安装版本与 system 的 Engine `29.9.3` / Compose `5.7.0` 候选不同，工具连接成功不证明候选兼容、安全升级或应用通过。

WSL 文件系统约 941 GiB 可用，`/mnt/c` 约 108 GiB 可用；Windows 物理设备对应关系、Docker 数据 VHD 所在卷/增长上限、独立执行节点尚未验证。检查时 TCP 8443/2222 未监听，只是时点观察，不是端口预留；不停止任何现有进程。完整平台 8 GiB 与执行区 16 GiB 分开预算，详见 [system](../architecture/system.md)，本机约 7.62 GiB 不能被当成同时承载两区的证据。

本次真正存在、可以在仓库根目录运行的入口：

```bash
python3 docs/acceptance/evidence/T-B01/collect_environment.py
# 用户已启动 Docker 时，可只读查询 Engine，不启动任何容器：
python3 docs/acceptance/evidence/T-B01/collect_environment.py --engine
python3 docs/acceptance/evidence/T-B01/check_static.py --self-test
# 联网只读刷新公开官方资料；部分来源不可达时退出非零并保留失败：
python3 docs/acceptance/evidence/T-B01/collect_sources.py
# 必须先按具体任务路径暂存并审阅，才检查暂存区：
git diff --check
git diff --cached --check
```

检查器只读本任务设计、链接、Schema/示例/合成反例及交接，生成 static-report.json；它不调用 Docker、Git receive、扫描器、模型或 CI。环境采集保留各命令退出码，`--engine` 还要求 Client/Server 均有真实结果，查询失败时返回非零；来源抓取 HTTP 200 只说明文档可取，不证明镜像存在/兼容/安全。没有 jsonschema 的成员应记录检查 NOT_RUN，W1 不自动安装；不使用缺验证的备用脚本报成功。负责人已按[确认记录](../acceptance/evidence/T-B01/user-confirmation.md)接受 B01 的 W1 文档交付，不需要冒签 C/D 评审才能记 Done。

后续 B02 在 A03/A05 通过后，以实际 Compose 文件补上启动/停止/健康检查命令并核验工具链；B04 提供独立执行资源及基础探针，C07 再做最小接收/最终 ref 实验。当前只有候选 [b01-design-v0.1](../acceptance/evidence/T-B01/deployment-plan.example.json)，不把它复制成可运行配置。C/D 首次接手先读 [T-B01 交接](../planning/ai-handoffs/T-B01/handoff.json)，核对固定 source_commit/接口版本和分层状态；未合并稿只供约定 SHA 的设计接续，不能当已集成依赖。

### 进入实施的检查清单

- A/B/C/D：填写姓名、账号、每人每周可投入人日及评审时间；按依赖排期，11-27 仍是目标。
- B：本次 CLI/Compose/Engine 只读复查通过；后续部署前重新核对候选版本、安全补丁、Windows 实体盘和 Docker 数据盘、端口及独立执行资源，WSL 空闲空间不能替代这些检查。
- B/C/D：在 ADR 中填精确版本/摘要、许可、安全公告和兼容依据；当前 Go/Node 已安装不代表选用，FastAPI 若被选用还需单独确认 Python 和锁文件。
- B/C/D：T-B02 和 T-B04 后先执行 T-C07 最小能力实验，再开展依赖它的完整集成实现；未覆盖写入口保持关闭。
- 服务器/域名影响目标部署，不阻止本地文档工作；模型凭据和发送范围只阻塞选做 AI。

## B02 必须补齐的实际启动说明

B 提交平台配置时，本指南必须同步写清：

- 真实配置文件路径、精确镜像版本/摘要、必要工具版本和 CPU/内存/磁盘预算。
- 创建本地配置的方法、随机凭据生成与注入、被忽略路径、文件权限，不把真实值写入文档。
- 具体启动/停止命令、项目名/配置路径、预期 URL、健康检查、测试账号获取方式；不能只写“运行 Compose”。
- 数据卷位置、重启后保存哪些数据、备份/恢复、升级与回退步骤。
- 平台配置和独立 Runner 配置分开；运行用户仓库代码之前必须过隔离门禁。
- 受保护分支的签名密钥注册/撤销、Web/API/合并签名、Squash、非作者审批、必需 context 和实际来源校验；不能只让成员看到绿色标记。
- 新仓库首写/导入等入口的接收策略安装、hook 重同步与升级后复验；扫描规则/情报更新、覆盖缺口、失败拒收/拒合并，以及举报/申诉/限制/恢复的实际操作。

本次不提供指向不存在 `compose.yaml` 或 `requirements.txt` 的伪启动命令。后续新增文件后才给出并实测这些命令。

## 本地配置与常见问题

- 凭据放 `.env`、`.local/` 或专用凭据系统；示例只能放占位值。用 `git check-ignore .env .local/example` 可核对忽略规则，不要输出配置内容。
- 端口占用：先确认进程归属，修改项目端口映射并同步文档；不得为了释放端口终止不明进程。
- 命令找不到：重新打开终端核对 PATH，并按官方安装文档处理；不需要安装“全部后端/前端依赖”才能写文档。
- 模板不出现：检查目标平台默认分支是否已有对应模板；只有本地文件时不会生效。
- 私有仓库/模型不可达：记录具体状态和测试条件，继续文档/替身工作；不把替身结果写成真实通过。
- 换行差异：遵守 `.editorconfig` 和 `.gitattributes`，不做无关全仓重排；不要重新规范化用户已有 `AGENTS.md`。
