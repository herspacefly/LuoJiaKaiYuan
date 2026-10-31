# 项目目录设计

采用单仓库，先按职责隔离，不复制 Gitea 源码。现有根目录 `AGENTS.md` 保留。以下目录均有实质说明；业务代码、容器配置与工作流本周不创建。

```text
<repository-root>/
├── AGENTS.md                    # 当前项目规则（已有）
├── README.md                    # 新成员入口和实际状态
├── CONTRIBUTING.md              # 参与开发最短路径
├── .editorconfig
├── .gitattributes
├── .gitignore
├── .github/                     # GitHub Issue/PR 模板
├── .gitea/                      # Gitea Issue/PR 模板
├── apps/                        # 未来扩展界面；当前只有边界说明
├── services/
│   ├── integration/             # 未来身份授权、事件与任务协调
│   ├── ai/                      # 未来模型调用适配
│   └── scanner/                 # 未来扫描任务适配与报告归一化
├── infra/                       # 未来平台部署、代理、Runner 隔离配置
├── scripts/                     # 未来已审查的项目维护脚本
├── tests/                       # 未来契约、集成及端到端验收
└── docs/
    ├── README.md
    ├── research/                # 官方来源及功能矩阵
    ├── architecture/            # 组件与目录设计
    ├── decisions/               # ADR
    ├── contracts/               # 对接边界；冻结后再生成接口定义
    ├── governance/              # 分工与工作流
    ├── security/                # 24 项代码检查、拦截策略与防攻击方案
    ├── planning/                # 里程碑和任务清单
    ├── plans/                   # 本次实施计划
    ├── onboarding/              # 新成员环境指南
    └── acceptance/              # 标准、模板、本次报告
```

## 后续落地位置

| 内容 | 后续位置 | 创建条件 |
| --- | --- | --- |
| 项目独立扩展页面 | `apps/portal/` | C 确认原生界面不能满足当前任务后再建；不重写 Gitea 页面 |
| 服务代码及其单元测试 | 各服务内 `src/`、`tests/` | W2/W3 已认领任务和运行时决策 |
| 平台开发部署 | `infra/platform/` | B 完成版本与持久化设计，文件包含启动/停止/恢复说明 |
| 隔离 Runner | `infra/runner/` | B/D 完成单独虚拟机或执行节点方案，不能并入平台数据网络 |
| 不可信扫描执行环境 | `infra/scanner/` | D 验证只读输入、资源限制、网络隔离和销毁 |
| 接收适配/可信门禁 | `infra/platform/`、`services/integration/`、受审 `scripts/` | B/C 证明正式扩展点/全入口/最终 ref 可控；D 验证规则/伪造/竞态；不开放仓库用户 hook |
| 对接契约 | `docs/contracts/` | C/D 冻结请求、错误、权限与兼容策略，之后提交 OpenAPI/JSON Schema |
| 跨服务回归 | `tests/contract/`、`tests/integration/`、`tests/e2e/` | 真实可运行目标已存在，标明替身/真实服务 |
| 验收附件 | `docs/acceptance/evidence/<task-id>/` | 实测后创建，记录脱敏输出；大体积原始文件不入 Git |

运行数据、凭据、备份统一放被忽略目录或外部卷；不放在代码目录。是否使用对象存储、Redis、消息队列由负载实测决定，本轮不预建。
