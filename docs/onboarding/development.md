# 新成员开发环境指南

2026-11-08：A05 文档复核已完成；B02 的 [Gitea/PG/Caddy 受控核心平台](../../infra/platform/README.md)已在本机 Engine 29.9.2 / Compose 5.6.1 真实启动。HTTPS、业务库正反例、停止启动及 down/up 临时数据保留通过，当前本机维护地址 `https://localhost:8443/`。SSH、用户写入口、跨机实例及正式验收尚未完成；本地维护部署不等于完整协作平台已验收。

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
| C 集成 | [C01 交接](../planning/ai-handoffs/T-C01/handoff.json)与所选服务运行时/锁文件 | 本地逻辑/替身可先做；当前无可写 API 或跨机实例，不直写 Gitea 表 |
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

最后一条必须同时有 Client/Server；CLI 可调用不证明 Engine 可用。用户恢复现有 Desktop/Ubuntu WSL integration 后，本轮现场 Engine 29.9.2 / API 1.56 / Compose 5.6.1 已通过受控维护部署。脚本允许稳定 Engine ≥29.9.2，并核验 Linux/amd64、API 和必需资源/安全能力、Swarm 未启用。29.9.3 是补丁推荐，不是已证明的功能最低版本，见[适用性及用户授权](../acceptance/evidence/T-B02/docker-version-assessment.md)。未升级或重启共享 Desktop；这些结果不扩大为生产、用户构建或独立执行区通过。

没有 Engine 时仍可按[平台手册](../../infra/platform/README.md#初始化与凭据)下载摘要锁定的官方独立 Compose 5.7.0，仅用于 `manage.py check --standalone-compose` 和 `collect_checks.py --standalone-compose`。本轮已验证真实配置、53 项单元/协议替身及脚本检查；这条静态路径不能启动服务或代替部署。

完整平台预算、独立执行节点与磁盘假设见 [system](../architecture/system.md)。本机约 7.62 GiB 历史内存观察、WSL 虚拟盘余量或 Docker 可达，不等于完整平台/执行区容量验收；Docker 数据 VHD 所在实体盘和余量应现场核对。

## B02 本地复现

以下入口已存在，均从仓库根执行。每人从 Git 取得约定 SHA 的配置和 [镜像锁](../../infra/platform/images.lock.json)，本地创建凭据；不交换整个平台镜像、数据卷或 `.local`：

```bash
python3 infra/platform/check_images.py
# 仅新副本首次初始化；已有 .local 时跳过 init，直接复用。
python3 infra/platform/manage.py init
python3 infra/platform/manage.py check
python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
python3 infra/platform/check_proxy.py --install-tool --report docs/acceptance/evidence/T-B02/proxy.json
# 在运行能力已核验的本项目受控测试主机上：
python3 infra/platform/manage.py pull
python3 infra/platform/manage.py up
python3 infra/platform/manage.py status
python3 infra/platform/manage.py export-ca
curl --noproxy '*' --cacert infra/platform/.local/ca.crt https://localhost:8443/api/healthz
python3 infra/platform/manage.py verify
python3 infra/platform/verify_runtime.py --report docs/acceptance/evidence/T-B02/runtime.json
python3 infra/platform/manage.py stop
python3 infra/platform/manage.py up
python3 infra/platform/manage.py down
```

本机已真实执行 `pull/up/verify/verify_runtime/stop/up`，并验证停止时 HTTPS 检查非零失败、重启后恢复健康；`verify_runtime` 内部的 down/up 验证了临时数据保留并仅清理自身标记。记录见 [runtime.json](../acceptance/evidence/T-B02/runtime.json)、[lifecycle-commands.json](../acceptance/evidence/T-B02/lifecycle-commands.json)和[实际部署清单](../acceptance/evidence/T-B02/deployment.json)。镜像签名、SBOM/完整依赖许可审核、正式核心采用与独立评审仍待完成。

不依赖 Engine 的代理验证入口 `check_proxy.py` 已完成真实原生 Caddy 2.11.9 配置校验、TLS、13 条路径正反例和不受信 CA 拒绝；[proxy.json](../acceptance/evidence/T-B02/proxy.json)归类为协议替身，因为后端只是可信合成 HTTP 服务，不能记 Gitea/PG 部署通过。`--install-tool` 将经 [tools.lock.json](../../infra/platform/tools.lock.json)锁定的官方工具安装到忽略 `.local/tools/`，核对发布包 SHA512/二进制 SHA256；工具签名仍 `NOT_RUN`。探针只监听临时回环端口，结束停止自身进程，诊断与临时 CA 留在 `.local/proxy-check-*`。

`init` 要求本地 UID 1000，生成独立业务库密码及平台密钥，放 `infra/platform/.local/secrets/`；目录 0700、文件与渲染 `app.ini` 0600，根忽略规则已覆盖。其他 UID 由 B 修正并验证映射，不 chmod 777/0644。重复初始化拒绝覆盖；不删 `.local` 重来或随意轮换卷中密码，丢失密钥可能无法解密原数据。秘密不进入输出、Git 或截图。

URL 固定 `https://localhost:8443/`，只绑定 `127.0.0.1`。代理独占入口 `ingress` bridge；Gitea/PG 只在内部 `edge/data` 网络，未发布宿主端口。代理白名单为 GET/HEAD 根页面、`/api/healthz`、`/api/v1/version`、`/user/login` 及受限静态资源；未知/编码变体和写方法默认 403。登录 POST、注册、上传、Git HTTP/SSH、仓库写入/导入/合并、Webhook、OAuth2、Actions、Packages、LFS、附件和镜像关闭。当前没有管理员或已发放测试账号；成功 SSH clone/push 仍 `NOT_RUN`，不能为演示绕过关闭状态。

`export-ca` 导出 Caddy 开发 CA 公开根证书至 `infra/platform/.local/ca.crt`，客户端用 `--cacert`，不用 `-k`，不自动安装系统信任。CA 私钥留在 Caddy 卷，不发给 C/D 或 worker；正式域名、公网 TLS 和跨机可达性尚未提供。

`stop` 保留容器/卷，`down` 删除本项目容器/网络并保留命名卷，`up` 继续使用原数据。卷由随机项目名前缀隔离，分别保存 PG、Gitea 数据/配置及 Caddy CA/状态；没有清盘或 `down -v` 入口。

`verify_runtime.py` 在本项目测试实例创建随机临时 DB 表和卷文件，测试业务库登录、跨库/错误密码拒绝，执行 `down/up` 核对数据后仅清理自身标记。它短暂中断本实例，已有使用者时先协调；启动受阻则不创建数据，故障/清理残留非零报告。该探针不证明真实仓库/账号全流程、完整 AC-RECOVERY 或 B06 空白恢复。

## C/D 首次对接和后续维护

C/D 的 `localhost` 不是 B 的电脑。当前没有跨机实例、平台测试身份、OAuth client、Webhook HMAC、API 写入入口、Runner 或独立执行资源。未来 B 另交明确地址/端口、网络范围、实例版本/SHA、角色和秘密注入位置、数据归属/重置方式，不自动公开 PG 或管理接口。集成服务使用独立 `integration` 库/角色，其密码仅经本地文件或凭据系统注入，不给它 Gitea DB/管理员凭据。

B04 基础隔离须真实通过并由 D 复核；C07/B08 再验证首写、全部开放写入口、正式 ref、策略安装/重同步。开放写入还需领域与安全评审，未通过保持维护状态，不先接 CI/扫描或普通用户仓库。模型配置缺失只影响获选 P1，不阻 P0 独立工作。

本次没有一致备份、空白恢复、升级或回退交付。B06/B07 按 [B01 设计](../architecture/system.md)为同一 checkpoint 的 DB/Git/附件/配置/密钥提供实测命令与证据；升级先审供应链/锁新摘要并在恢复克隆演练。DB 迁移后回退须整组恢复匹配备份，不只切旧镜像，不覆盖真实数据，不声称 RPO/RTO 达标。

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
