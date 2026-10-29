# 新成员开发环境指南

适用阶段：W1 文档工作可立即进行；W2 起的应用环境等 B 完成真实配置后再启用。当前仓库没有 Compose、应用入口或依赖锁文件，**没有可运行的业务服务**。

## 第一次加入（约 30–60 分钟）

1. 安装 [Git](https://git-scm.com/downloads/) 和 [VS Code（Windows 官方指南）](https://code.visualstudio.com/docs/setup/windows) 或熟悉的 Markdown 编辑器。Windows 建议使用 PowerShell；系统默认终端可完成本周工作。
2. 从负责人取得当前仓库副本/获准的 clone 地址和集成基线。负责人本机固定工作目录如下，其他成员使用自己的本地路径，不混用旧 `LuoJiaKaiYuan` 项目。

```powershell
Set-Location 'D:\.MyLearning\VSCodeProject\ZhiXieYunShu'
git --version
git status --short --branch
git log -1 --oneline
```

预期：可显示 Git 版本、当前分支和最新提交。调查时最新短 SHA 为 `5a20cfb`，后续提交变化正常，不强制重置回该提交。已有改动先核对，不运行清理/重置命令。

3. 仅为本仓库配置个人提交身份（以下占位值先替换；邮箱按本人隐私选择）。

```powershell
git config --local user.name 'YOUR_NAME'
git config --local user.email 'YOUR_EMAIL'
```

4. 打开 `README.md` 和 `docs/README.md`。VS Code 用 `Ctrl+Shift+V` 预览 Markdown。Mermaid 图可用支持 Mermaid 的预览器阅读；不支持时查看图后的组件和数据流说明。无需为读文档安装业务依赖。
5. 读 `AGENTS.md` → team → backlog → criteria。认领角色和任务，记录姓名/账号。A 审阅整体，B 开始 T-B01，C 开始 T-C01，D 开始 T-D01。
6. 按团队确认基线建任务分支，修改一份文档并自查；当前已有未跟踪文件时不要顺手全部提交。参考 [workflow](../governance/workflow.md)。

## 本周文档自查

```powershell
git status --short --branch
git diff --check
git diff --stat
git ls-files --others --exclude-standard
```

`git diff` 默认不包含未跟踪文件，所以要按最后一条列出的新增文件逐一预览：链接可打开、引用 ID 存在、状态没有把计划写成现状、命令占位值有说明。模板成对修改，确保 `.github` 与 `.gitea` 对应内容一致。按 [证据模板](../acceptance/evidence-template.md) 记录检查和未运行项。

W1 上手完成条件：能找到本人目录、认领一个无依赖文档任务、说明输入/交付物/验收、打开功能矩阵和架构、按模板准备一个本地可评审改动。无需启动数据库或调用商业模型。

新增必读：[24 项代码安全方案](../security/code-security-plan.md) 和 [攻击场景验收](../acceptance/security-cases.md)。B 做接收/签名/全入口与执行区设计，C 做可信结果/最终合并/举报契约，D 做三类扫描/情报/正负样例；AI 使用其他模型 API，后于 P0 安全基线。当前仍无安全服务可启动。

## 后续应用开发准备（当前可安装工具，但不是启动平台）

| 角色 | 后续工具 | 现在做什么 | 进入实施的条件 |
| --- | --- | --- | --- |
| B 平台 | Docker Engine/Desktop + Compose 插件；可用的独立 VM | 核对系统支持、资源和磁盘，完成 B01 | ADR 已确认；B02 提交真实 Compose、版本及配置说明 |
| C 集成 | 与选定框架匹配的运行时、包管理器 | 在 C01 记录候选版本和锁文件方案 | 不先全局装一套未经确认的业务依赖 |
| D AI/扫描 | 候选工具镜像和隔离执行环境 | 在 D01 比较兼容、许可、样例和资源 | D05/D06 被选择且满足隔离/模型配置 |
| A 文档/验收 | Git、编辑器、浏览器 | 维护入口、任务和证据 | 负责人的本地文档环境已足够 |

Windows 容器开发建议阅读 [Docker Desktop Windows 要求](https://docs.docker.com/desktop/setup/install/windows-install/)、[Compose 安装方式](https://docs.docker.com/compose/install/) 和 [WSL 官方指南](https://learn.microsoft.com/en-us/windows/wsl/install)。按官方安装器配置 WSL2/虚拟化；涉及重启时先保存工作。Linux 使用官方 Engine/Compose 插件方案。Docker Desktop 自带 Compose，不另装旧的 `docker-compose` 工具。

安装后可自行核对（本次没有据此启动服务）：

```powershell
docker --version
docker compose version
# 启动自己的 Docker Desktop 后才检查 Engine 连接：
docker version
```

预期：前两条显示版本；最后一条 Client 和 Server 均可达。若只显示 Client，先按官方步骤启动/修复本机 Engine，不因没有本项目 Compose 就随意启动历史服务。

本次机器检查值：Git `2.53.0.windows.1`、PowerShell `7.6.5`、Docker CLI `29.9.2`、Compose `v5.6.1`、Python `3.13.9`、Node `v24.18.1`。这些是**本机现有工具版本，不是项目支持矩阵**；没有验证 Docker Engine 可达、框架兼容或业务运行。B01/C01 另行冻结项目版本。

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
