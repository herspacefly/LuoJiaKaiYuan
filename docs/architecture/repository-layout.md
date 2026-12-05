# 项目目录设计

本仓库通过配置、模板、补丁和独立服务扩展 Gitea。维护分工见[团队职责](../governance/team.md)。

| 目录 | 内容 |
| --- | --- |
| [infra/platform/](../../infra/platform/) | 核心平台部署、代理、Gitea 定制界面与备份恢复 |
| [services/integration/](../../services/integration/) | Gitea 集成、AI 工作台和 Office 服务 |
| [services/review/](../../services/review/) | 发布审核、审核员身份与管理界面 |
| [services/awards/](../../services/awards/) | 仓库获奖核验与展示 |
| [services/repository_import/](../../services/repository_import/) 与 [services/upstream_sync/](../../services/upstream_sync/) | 仓库导入与 Fork 上游同步 |
| [infra/runner/](../../infra/runner/) | 受控 CI 执行环境 |
| [services/scanner/](../../services/scanner/) 与 [infra/scanner/](../../infra/scanner/) | 扫描服务和执行配置 |
| [scripts/](../../scripts/) 与 [tests/](../../tests/) | 运维脚本、契约与跨服务验证 |
| [docs/](../README.md) | 用户指南、架构、契约与验收记录 |

平台 UI 使用 [Gitea 定制目录](../../infra/platform/gitea-custom/README.md)，服务专用页面和测试随各服务维护。

## 后续落地位置

| 内容 | 后续位置 | 创建条件 |
| --- | --- | --- |
| 服务代码及其单元测试 | 各服务内 `src/`、`tests/` | W2/W3 已认领任务和运行时决策 |
| 平台开发部署 | `infra/platform/` | B 完成版本与持久化设计，文件包含启动/停止/恢复说明 |
| 隔离 Runner | `infra/runner/` | 本轮采用B04共机专用受限运行时；只执行固定受审无害输入，保持平台数据网络隔离 |
| 不可信扫描执行环境 | `infra/scanner/` | D 验证只读输入、资源限制、网络隔离和销毁 |
| 接收适配/可信门禁 | `infra/platform/`、`services/integration/`、受审 `scripts/` | B/C 证明正式扩展点/全入口/最终 ref 可控；D 验证规则/伪造/竞态；不开放仓库用户 hook |
| 对接契约 | `docs/contracts/` | C/D 冻结请求、错误、权限与兼容策略，之后提交 OpenAPI/JSON Schema |
| 跨服务回归 | `tests/contract/`、`tests/integration/`、`tests/e2e/` | 真实可运行目标已存在，标明替身/真实服务 |
| 验收附件 | `docs/acceptance/evidence/<task-id>/` | 实测后创建，记录脱敏输出；大体积原始文件不入 Git |

运行数据、凭据、备份统一放被忽略目录或外部卷；不放在代码目录。是否使用对象存储、Redis、消息队列由负载实测决定，本轮不预建。

## 当前检查入口

T-A01 的 [静态检查记录](../acceptance/evidence/T-A01/2026-11-01-static-checks.md) 提供可直接在仓库根目录复跑的命令，检查真实文件链接、锚点、职责目录、UTF-8/LF、忽略规则和交接 Schema；不安装依赖或启动服务。业务运行入口须随未来实现、锁文件和使用说明交付，不能把本次文档检查描述成业务测试。
