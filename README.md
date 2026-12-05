# 珞珈开源

珞珈开源是面向武汉大学师生的自托管代码协作平台。个人和团队可以在浏览器里管理代码、文档和项目，用 Git 保存版本，并在发布前组织评审。

[下载发行版](https://github.com/herspacefly/LuoJiaKaiYuan/releases) · [用户指南](docs/guides/beginner-guide.md) · [部署手册](infra/platform/README.md)

## 功能

- **代码协作** — 创建和导入 Git 仓库，管理组织、协作者和分支，通过 Issue、Pull Request 和 Release 协调工作。
- **在线文档** — 在仓库内预览图片，使用 ONLYOFFICE 查看和编辑 DOCX、XLSX、PPTX 和 PDF。编辑草稿与提交到 Git 分开操作。
- **仓库导入与同步** — 导入包括已授权私库在内的外部仓库，同步 Fork 的上游变更。
- **发布审核** — 提交发布申请，跟踪审核与复审进度，由管理员维护审核员资格。
- **AI 工作台** — 配置模型服务后，可围绕仓库文件进行对话，并在授权范围内处理协作任务。
- **项目展示** — 浏览公开项目和 Star 排行，展示已核验的项目获奖信息。

## 快速开始

使用已有站点时，从[用户指南](docs/guides/beginner-guide.md)了解如何注册、创建仓库、上传文件和查看历史。

自托管核心平台使用 Gitea、PostgreSQL 和 Caddy。准备 Linux/amd64、Python 3.12、Docker Engine 和 Docker Compose 插件，并按[部署手册](infra/platform/README.md#初始化与凭据)核对宿主 UID、版本和端口要求。获取源码后，在仓库根目录执行：

```bash
python3 infra/platform/manage.py init
python3 infra/platform/manage.py check
python3 infra/platform/manage.py pull
python3 infra/platform/manage.py up
python3 infra/platform/manage.py status
```

`init` 仅在新实例上执行一次。核心平台默认从 `https://localhost:8443/` 访问。开发 CA 的导出与 HTTPS 验证步骤见[平台手册](infra/platform/README.md#启动验证和停止)。

完整产品按以下顺序装配，每一步都用[发布校验脚本](scripts/release/README.md)确认文件字节和运行解释器：

| 顺序 | 组件 | 入口 |
| --- | --- | --- |
| 1 | Gitea + PostgreSQL + Caddy | [核心平台手册](infra/platform/README.md) |
| 2 | 发布审核（systemd + OAuth） | [审核服务部署](services/review/deploy/README.md) |
| 3 | 首页公开快照 | [平台手册·首页公开快照](infra/platform/README.md#首页公开快照) |
| 4 | AI 工作台 | [工作台部署](services/integration/chat/deploy/README.md) |
| 5 | 在线 Office | [Office 服务](services/integration/office/README.md) |
| 6 | 获奖申报 | [获奖服务](services/awards/README.md) |

## 文档

| 内容 | 入口 |
| --- | --- |
| 系统架构 | [架构说明](docs/architecture/system.md) |
| 平台维护 | [核心平台](infra/platform/README.md)、[备份与恢复](infra/platform/backup-recovery.md) |
| 在线文档 | [Office 服务](services/integration/office/README.md) |
| 导入与同步 | [仓库导入](services/repository_import/README.md)、[上游同步](services/upstream_sync/README.md) |
| AI 和审核 | [AI 工作台](services/integration/chat/README.md)、[发布审核](services/review/README.md) |
| 安全与隔离 | [代码安全](docs/security/code-security-plan.md)、[执行环境](infra/runner/README.md) |
| 参与贡献 | [贡献指南](CONTRIBUTING.md)、[文档索引](docs/README.md) |
