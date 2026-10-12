# 实现说明

## 数据与调用关系

```mermaid
flowchart LR
  UI[React 中文工作台] --> API[FastAPI /api/v1]
  API --> DB[(平台 SQLite)]
  API --> Git[Gitea 官方 API]
  Client[Git 客户端] --> Git
  Git --> Repo[(本地 Git 仓库)]
  Git --> Hook[签名 Webhook]
  Hook --> DB
  DB --> Queue[持久化任务 Worker]
  Queue --> Git
  Queue --> Static[Tree-sitter / Winnowing]
  Queue --> Model[配置的兼容模型服务]
```

平台数据库用 SQLAlchemy 建模、Alembic 迁移，SQLite 开启 WAL 和外键。Gitea 负责真实密码验证、私有仓库、分支、提交、合并请求与 HTTP clone/push。文件读取和 API 代操作先通过平台权限检查，再调用 Gitea；没有模拟生产 Git 服务。

## 后端模块

| 文件 | 职责 |
| --- | --- |
| `app/models.py`、`db.py` | 关系模型、SQLite 持久化、会话与事务 |
| `app/auth.py` | 登录会话、CSRF、角色与课程／项目权限、操作审计 |
| `app/api.py` | 账号、课程、作业、仓库、提交复核、作品、看板、AI 与任务 API |
| `app/schemas.py`、`responses.py` | Pydantic 输入及工作台响应契约 |
| `app/gitea.py` | 官方 API、UTF-8 文件、固定版本源文件、实际 diff 与 Webhook |
| `app/analysis.py` | 多语言解析、语法与规范建议、源行号与 Winnowing 指纹 |
| `app/ai.py` | OpenAI 兼容调用、结构验证、SSE 和真实错误 |
| `app/jobs.py` | 持久化认领、失败重试、启动恢复、批改与查重任务 |
| `app/identity.py` | 学校身份提供方的适配协议，首版未启用 SSO |
| `app/cli.py`、`bootstrap.py` | 管理员、独立示例初始化、接口导出、跨平台 Gitea 初始化 |

所有业务接口以 `/api/v1` 开头；Swagger 位于 `/docs`，结构化 schema 位于 `/openapi.json`。平台会话通过 HttpOnly cookie 保存，修改请求附 `X-CSRF-Token`。CSV 每行独立结果，密码仅转交 Gitea。

## 提交与评分契约

`Submission` 存储不可变的 `commit_sha`。`Review`、AI 报告及查重证据绑定该提交，仓库分支向前移动不会改写旧 SHA。重交新建记录，看板和查重使用每个个人／小组的最新记录，提交详情保留所有历史。

AI 报告包含 `static.executed=false` 与参考结论。任务处理器不写成绩字段。人工复核 `approved` 无条件取该作业 `max_score`，请求中传递的其他 score 被忽略。人工降分必须提供功能／限制依据，修改已提交作业的评分规则会被拒绝。

项目默认私有。学生只能读本人、成员项目和主动发布作品；教师／助教必须属于课程才能读其作业。教学角色也要求对应账号角色。课程工作人员的只读审阅权限不等于仓库协作写入权限。公开作品仍需登录且不自动开放 Git 客户端。

## 持久化任务和故障

单 API 进程启动一个 Worker，数据库条件更新认领 pending 任务，状态为 pending → running → completed／failed。启动恢复 running 为 pending，服务类错误最多尝试三次，失败后由发起者或管理员手动重试。当前全局串行处理，避免小范围试用时不受控并发；扩容应切换独立任务队列。

静态解析和查重不需要外部模型。模型未配置时批改报告明确标记 AI 不可用。已配置但模型返回错误时失败，不伪造建议，不回退云端。校内模式限制主机、禁止代理和重定向。响应位置验证避免模型引用不存在文件与行号。

查重只比较同一作业的有效最新版本，按语言分组，排除教师模板指纹、生成目录和同项目内部提交。报告保存原始片段、原始行号、双方 SHA 与最近提交版本，供教师记录人工判断。依赖目录和单文件／上下文限制在服务层执行。

## 前端与运行

Vite 构建的 React 页面由 FastAPI 同源提供，开发模式使用 Vite 代理。React Query 加载真实数据，中文页面覆盖空数据、加载、失败重试、离线服务和禁用 AI；Monaco 及必要语言包均在本地构建。工作台实体类型由后端 OpenAPI 生成，Git 响应遵循 Gitea 协议。

Windows 使用隐藏后台进程、项目所属 PID 记录和子进程校验；Gitea 位于 E 盘，数据与日志位于项目 `.data`。Linux 可以用 CLI 初始化后运行相同后端和 Gitea，当前验收在 Windows 完成。
