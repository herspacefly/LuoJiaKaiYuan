# 环境与文档复核记录

日期：2026-10-31，Asia/Shanghai。操作者：Codex；独立人工评审未运行。修改前 HEAD：`1ba6fd0`，分支 `ZhiXieYunShu(Zhang)`，工作区干净。本记录覆盖当前 WSL 副本的文档修正和只读排查，不替代首次初始化历史报告或业务验收。

## 修正范围与结果

- AGENTS、README、目录设计与开发指南：明确当前 WSL 工作副本，Windows 路径和工具值标为历史记录；未访问或同步历史副本。
- ADR-0001、契约、任务与里程碑：先完成基础隔离和最小能力实验，再实施完整集成；候选基线确认与运行可行性分开，未冻结组件版本。
- 安全方案：W1 设计、W2 起实验；接收预算在开放前压测冻结。
- 功能矩阵与验收：身份复用所需 OAuth 为 P0，保护分支仅 Squash；区分 M2 分项演示与后续整体安全通过；CI 前基础隔离、Runner 后完整回归均需证据。
- 既有角色、任务 ID、人日估算和目标日期保留。实验范围及依赖调整后仍需 A/B/C/D 重估人日；未因文档修正将任务标为 Done。

## 实际命令与环境证据

以下命令在当前仓库或当前会话执行，无服务启停、依赖安装或容器运行：

| 命令 | 实际结果 | 判定 |
| --- | --- | --- |
| `git status --short --branch`、`git log -5 --oneline` | 修改前工作区干净；已有跟踪分支与提交历史 | PASS：只读调查 |
| `rg --files -g AGENTS.md`、读取相关 Markdown | 只有根 AGENTS；本次修改涉及规则、环境、计划、契约与验收文档 | PASS：范围核对 |
| `docker --version`、`docker compose version` | `/usr/bin/docker: Input/output error`，shell 报执行失败；同轮后续复查均退出 0，版本分别为 29.9.2 / v5.6.1 | 初查 FAIL；复查 PASS：CLI 版本查询 |
| `ls -l /usr/bin/docker /mnt/wsl/docker-desktop/cli-tools/usr/bin/docker`、`stat /mnt/wsl/docker-desktop/cli-tools/usr/bin/docker` | 软链接指向 Desktop 集成目录；目标文件元数据可读，执行失败 | 仅支持路径判断，不证明文件完整或挂载正常 |
| `wsl.exe --version` | WSL 2.7.11.0，退出 0 | PASS：版本查询 |
| `wsl.exe --list --verbose` | Ubuntu-24.04 Running/2；docker-desktop 初查 Stopped/2、复查 Running/2，退出 0 | PASS：状态查询；复查后端运行 |

Windows 命令的输出经 Python `subprocess` 捕获并按 UTF-16LE 解码；外层查询使用 10 秒超时。上一轮同日只读检查还运行 `uname -sr`、读取 `/proc/version` 和 `/etc/os-release`、`git --version`、`go version`、`node --version`、`npm --version`、`free -h` 和 `df -h .`，结果见开发指南环境表；本轮未将其重复为新的构建验证。

初查 Desktop 停止与 CLI I/O 错误同时存在；同轮复查 CLI/Compose 已正常，额外执行 `timeout 15 docker version --format '{{json .}}'` 退出 0，Client/Server 均为 29.9.2，Desktop 4.97.0，连接可达。本次没有执行启动或修复，外部状态变化原因未知，尚未确定最初错误根因。故障复发时的恢复操作、重试顺序和预期结果已写入[开发指南](../onboarding/development.md)；遵守负责人此前“不启动服务”的边界，本次未执行恢复；仅确认工具链连接复查通过，不宣称容器运行通过。未读取或输出凭据、Docker 配置内容及私有仓库源码。

## 文档检查与验收限制

使用一次性 `python3 -` 标准库检查相对文件链接、矩阵唯一 ID/九字段/来源编号、任务六字段/依赖存在及无环、单角色人日汇总、双平台模板一致性；执行 `git diff --check` 和提交前 `git diff --cached --check`。实际结果：107 个相对文件链接可达；37 项任务六字段非空、依赖存在且无环；116 项矩阵九字段齐全、ID 唯一、来源编号存在；四组双平台模板一致；单角色人日仍为 A 6.5/B 12.5/C 14.5/D 16.5。优先级 P0 49/P1 33/P2 21/P3 12/不排期 1。Git 差异检查通过。这些是文档静态检查，不是应用测试。

业务单元/集成/部署、容器运行、接收/合并能力实验、43 项安全场景和空白恢复：全部未运行。组件精确版本、成员账号/容量、执行区资源及目标服务器仍待实际调查和负责人/成员供证；模型仅影响 P1，学校 SSO 不在范围。

## 后续交接

1. B 保留 CLI/Compose/Client/Server 复查证据；进入获准部署任务后补容器、卷和网络检查。若 I/O 错误复发，按开发指南排查，不清空数据或自动重装。
2. B 补资源与版本证据，C/D 评审契约和工具，A 完成成员账号/容量及候选 ADR 确认；未满足条件不启动部署任务。
3. 条件满足后按 B02 → B04 基础隔离 → C07 最小能力实验 → 完整集成与安全实现推进。能力不成立先评审方案，不降低门禁。
