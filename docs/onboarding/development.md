# 新成员开发环境指南

历史验证（2026-11-09）：B02 的 [Gitea/PG/Caddy 受控核心平台](../../infra/platform/README.md)已在本机 Engine29.9.2 / Compose5.6.1 运行。HTTPS、数据库隔离、停止/重建持久化、原生登录/退出、本机 C/D 只读身份以及临时实例 SSH 鉴权均有真实证据。B02受控本机范围已通过实际回归与非作者AI技术复核，采用决定见[ADR-0003](../decisions/0003-b02-controlled-baseline.md)。主实例SSH/仓库写入口继续关闭；完整OCI发布者链、生产审核与跨机联调仍未通过，不扩大结论。

2026-11-16：B05固定样例Actions与D04身份/隔离/销毁回归已在各自受限范围交付，见[操作手册](../../infra/runner/actions.md)、[D04真实证据](../acceptance/evidence/T-D04/README.md)和[D04交接](../planning/ai-handoffs/T-D04/handoff.json)。专用daemon采用独占预建桥与空地址池，平台docker0已恢复；不要用旧`bridge=none`配置覆盖后重启。固定演练实例已销毁，原平台Actions仍关闭。后续C08等任务仍须满足各自全部前置，不把本轮结项当作完整CI或可信门禁通过。

2026-11-18 现状：Workbench 只读核对的服务器为 Engine 29.9.3 / Compose 5.7.0 / Gitea 28.3.0；三服务健康、经开发 CA 验证的 HTTPS 健康检查通过，B04 专用运行时无容器。它与下述 WSL 历史环境是两个环境。C03/C04/C09 与 D05 的一次性演练已有证据，C08 的候选门禁、真实 OAuth 组合与 staging 证据已在 PR #35 完成本轮复验；不据此开放现役写入口。版本、异常和未验证项见[仓库审计](../governance/audits/2026-11-18-repository-cleanup.md)。

## 第一次加入

1. 安装 [Git](https://git-scm.com/downloads/) 和 [VS Code](https://code.visualstudio.com/docs/setup/windows) 或熟悉的编辑器。WSL 用户在 WSL 窗口打开仓库，终端、Git 和文件指向同一 Linux 副本，参考 [Microsoft 文件系统建议](https://learn.microsoft.com/en-us/windows/wsl/filesystems)。读写文档不依赖 Docker。
2. 每人独立 clone；核对 `origin` 的 fetch/push 均为 `herspacefly/LuoJiaKaiYuan`，当前集成基线为 `ZhiXieYunShu(Zhang)`，`MVP` 只保存历史实现。

```bash
cd <repository-root>
git --version
git status --short --branch
git log -1 --oneline
git remote -v
git worktree list --porcelain
```

`<repository-root>` 替换为自己的当前副本。发现已有改动或其他 worktree，先核对归属，不 reset/清理。历史报告 SHA 只是当时快照，不要求回退。

3. 仅为本仓库配置个人提交身份，占位值替换为本人姓名和隐私邮箱：

```bash
git config --local user.name 'YOUR_NAME'
git config --local user.email 'YOUR_EMAIL'
```

4. 阅读 `AGENTS.md`、[分工](../governance/team.md)、[工作流](../governance/workflow.md)、[任务清单](../planning/backlog.md)及[执行矩阵](../planning/task-execution.md)，再看本人任务交接和安全要求。A05 的强制容量/排期、成员复述和额外签署已由用户取消，不重新收集；姓名/账号按既有分工，不由 AI 指定。
5. 从已核实基线创建唯一任务分支。AI 可按已有授权正常推自己的分支并创建/更新 PR；未完成联调用 Draft，套餐明确不支持时按 workflow 用禁止合并的 `[WIP]` 普通 PR。纯文档检查后自动推默认分支，代码/配置/重要架构与混合变更走 PR；不夹带未合并实现、不强推、不向 `MVP` 提交当前开发。

## 工具和当前环境

| 角色 | 本阶段入口 | 运行边界 |
| --- | --- | --- |
| B 平台 | Python 3.12 标准库、Docker Engine/Compose；[平台手册](../../infra/platform/README.md) | 配置/单元测试可独立完成；真实启动需安全补丁和测试资源 |
| C 集成 | [C01 交接](../planning/ai-handoffs/T-C01/handoff.json)与所选服务运行时/锁文件 | 本地逻辑/替身可先做；现役维护实例无开放写 API；一次性联调按 C03/C04/C09 等任务手册，不直写 Gitea 表 |
| D 扫描/AI | [D01 交接](../planning/ai-handoffs/T-D01/handoff.json)、无害固定样例 | 扫描/作业须过 B04 隔离；模型还需供应商/范围/预算批准 |
| A 文档/验收 | Git、编辑器、证据与标准 | 真实运行和独立评审按任务核验，不沿用历史成功 |

Windows 使用现有 [Docker Desktop WSL2 集成](https://docs.docker.com/desktop/features/wsl/)；Linux 按 [Engine](https://docs.docker.com/engine/install/)与 [Compose 插件](https://docs.docker.com/compose/install/)官方方案。不为绕开错误另装第二套 Engine，或用旧 `docker-compose` 替代插件。

```bash
python3 --version
id -u
docker --version
docker compose version
docker version
```

最后一条必须同时有 Client/Server；CLI 可调用不证明 Engine 可用。2026-11-09 的 Desktop/Ubuntu WSL integration 历史验证中，Engine 29.9.2 / API 1.56 / Compose 5.6.1 已通过受控维护部署。脚本允许稳定 Engine ≥29.9.2，并核验 Linux/amd64、API 和必需资源/安全能力、Swarm 未启用。29.9.3 是补丁推荐，不是已证明的功能最低版本，见[适用性及用户授权](../acceptance/evidence/T-B02/docker-version-assessment.md)。未升级或重启共享 Desktop；这些结果不扩大为生产、用户构建或独立执行区通过。

没有 Engine 时仍可按[平台手册](../../infra/platform/README.md#初始化与凭据)下载摘要锁定的官方独立 Compose 5.7.0，仅用于 `manage.py check --standalone-compose` 和 `collect_checks.py --standalone-compose`。本轮已验证真实配置、77 项单元/协议替身及脚本检查；这条静态路径不能启动服务或代替部署。

完整平台预算、独立执行节点与磁盘假设见 [system](../architecture/system.md)。本机约 7.62 GiB 历史内存观察、WSL 虚拟盘余量或 Docker 可达，不等于完整平台/执行区容量验收；Docker 数据 VHD 所在实体盘和余量应现场核对。

## B02 本地复现

每人独立 clone 约定 SHA，核对官方镜像锁，在新副本生成各自秘密；不能交换整份 `.local`、管理员材料或数据卷。从仓库根执行：

```bash
python3 infra/platform/check_images.py
# 仅新副本首次初始化；已有 .local 时跳过。
python3 infra/platform/manage.py init
python3 infra/platform/manage.py check
python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
python3 infra/platform/manage.py pull
python3 infra/platform/manage.py up
python3 infra/platform/manage.py export-ca
python3 infra/platform/manage.py verify
python3 infra/platform/onboard.py --prepare-read-tokens --report docs/acceptance/evidence/T-B02/onboarding.json
python3 infra/platform/verify_session.py --report docs/acceptance/evidence/T-B02/session.json
```

首次 UID1000、文件0600/目录0700等约束、停启及故障恢复详见[平台手册](../../infra/platform/README.md)。`init` 拒绝覆盖；不要删除 `.local` 重来，不随意轮换卷中密码，不 chmod777/0644。平台 `stop/down` 均保留卷，没有清盘入口。`verify_runtime.py` 会短暂中断本项目，以自己的随机表/文件验证 down/up 保留并清理；本轮结果PASS，不代表 B06 空白恢复。

当前 URL `https://localhost:8443/` 只发布127.0.0.1:8443；Gitea/PG无宿主端口。开发 CA 公开证书在 `infra/platform/.local/ca.crt`，按请求使用该 CA，不用 `-k`；不导出 CA 私钥、不自动安装系统信任。代理独占 ingress bridge，edge/data 内部；代理普通 bridge 出口未另设强制防火墙。

修改 Caddyfile 后执行 `python3 infra/platform/manage.py reload-proxy`，明确只重建代理；普通 `up` 不保证重新读取绑定文件内容。维护白名单允许精确身份读与同源登录/退出；注册、仓库写入/Git、管理 UI及其他未知路径仍403。原生代理+合成上游27条路径/来源反例仅计协议替身；[session.json](../acceptance/evidence/T-B02/session.json)才是真实登录、错误密码、跨站拒绝及旧 Cookie 失效证据。

## C/D 本机接入与后续边界

[账号与接入指南](../../infra/platform/onboarding.md)和[机器清单](../acceptance/evidence/T-B02/onboarding.json)提供 URL、CA 指纹、测试账号、版本和秘密文件注入位置。C/D 各有非管理员受限测试账号，Token 仅 `read:user`；匿名/错误 Token401，正确身份200。只允许获准消费者读取自己的账号文件，不给管理员密码或 Token，不通过聊天/仓库分发秘密。重复运行不会重置账号，平台重建后凭据/ID/Token保持已实测。

内部集成库使用 `postgres:5432/integration`、独立 `integration` 角色，仅注入相应密码文件；不直写 Gitea 表，不公开 PG，不给 worker 数据库凭据。该 B02 维护实例不开放 OAuth client、Webhook 或写接口；C03/C04 等后续任务已在一次性实例中配置并验证相应能力，角色和接口以各任务当前契约为准。

`verify_ssh.py` 已用同一镜像的独立临时实例验证正确密钥登录、错误客户端密钥和错误服务端公钥拒绝；该项目已自行清理，正式平台 SSH 仍关闭。仓库 clone/push 与角色演示由 B03 接续，完整接收/最终 ref 由 C07/B08 验证；不提前开放写入口，也不反过来以这些下游结果阻塞 B02 的传输准备。

本机 `localhost` 不是其他成员的电脑。跨机隧道只提供模板，没有实际第二端/主机授权，不声称跨机已验收。Runner/扫描需 B04 独立执行区，不能用当前平台主机执行上传代码。模型仍无外发或预算授权。

## 供应链与维护交付

[本机完成清单](../acceptance/evidence/T-B02/local-completion.md)区分已验证内容和真正剩余条件。组件/许可材料采集已通过，PG/Caddy SBOM/Provenance已与锁定摘要绑定；Caddy 应用发布归档签名已验证并匹配部署二进制。完整 OCI 发布者签名、依赖完整性/许可独立审核与正式采用仍pending，不能用摘要或运行PASS替代。

复跑供应链、Go/Cosign工具锁和缓存用途见平台手册。Go只读取构建元数据及下载公开模块许可，不执行源码。B06 已合入并完成受限恢复演练；B07 的新临时安装、实际数据持久性、精确清理、28.3.0 → 28.4.0 隔离升级以及同一旧 checkpoint 在另一空白项目回退已通过。当前源码与报告见 [B07 证据](../acceptance/evidence/T-B07/README.md)。现役平台保持 28.3.0，镜像锁不变；本轮采用 AI 技术审核；生产采用和完整平台验收未运行。DB 迁移后回退须匹配整组备份。

## B07 单服务器复现入口

B07 不新增部署版本，而是把 B02 平台、B04/B05 Runner、B08 接收保护和 B06 恢复串成同一套维护流程。新成员先运行只读源码预检：

```bash
python3 scripts/tb07_preflight.py check --level local
python3 scripts/tb07_preflight.py show first-install
```

本地 `PASS` 只说明配置、摘要锁、资源/端口和关闭入口符合操作 profile，不代表 Docker 部署、恢复或验收通过。真实维护前必须运行 `check --level integration`；它还会核对前置交接和 B06 验收源码摘要，任何缺项或漂移都保持停写。

完整的首次安装、启停、Runner 一次性身份、日志、残留回收、备份恢复、B08 重同步、升级回退和故障步骤统一见 [T-B07 操作手册](../../infra/operations.md)。不要从旧分支复制脚本、创建第二份 Compose、暴露 socket，或在数据库迁移后直接切回旧镜像。

## 自查和故障排查

```bash
git status --short --branch
git diff --check
git diff --stat
git ls-files --others --exclude-standard
git check-ignore infra/platform/.local/platform.env infra/platform/.local/secrets/gitea_db_password
# 按本任务具体路径暂存并审阅之后：
git diff --cached --check
```

文档检查核对链接、命令入口、状态和差异，未跟踪文件单独预览。W1 设计自查可按 [B01 证据](../acceptance/evidence/T-B01/README.md)复跑，不把历史静态 PASS、Docker 查询或协议替身当成本次平台结果。

- Docker 不可达：检查现有 Desktop 的 Linux containers/WSL2 引擎、`Ubuntu-24.04` 集成和 PATH，再查版本。按 [官方故障排查](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/)处理；重启共享 Desktop/WSL 前协调工作负载，不 factory reset、清卷或替换系统软链接。
- 端口占用：识别对象后由 B 调整方案和测试；维护入口拒绝随意改 host/port，不终止不明进程。
- 配置/镜像/TLS 失败：保留退出码和脱敏证据，修复具体原因，不删测试、放宽门禁、切不明镜像站或禁用 TLS 校验。
- 真实条件未齐：继续本地逻辑和明确替身，相应联调/验收项记 `BLOCKED`/`NOT_RUN`；修复由任务 AI 完成，不把补代码交回成员。
- 换行/模板：遵守 `.editorconfig`/`.gitattributes`；目标平台默认分支实际包含模板后再验 UI，本地文件不等于生效，不做无关全仓重排。
