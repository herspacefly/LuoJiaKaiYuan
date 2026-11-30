# “珞珈开源”榜题评分细则核对（2026-11-28）

本表依据 `操作手册.docx` 的 10 个评分点逐条核对现役产品与远程仓库，区分**实测**、**推断**与**未验证**。
核对对象：`https://121.199.46.119:18443/`（Gitea 28.3.0 + Caddy，Compose 项目 `luojia-b02-a8a11e8d`）与
仓库默认分支 `ZhiXieYunShu(Zhang)`。核验以实际请求结果为准，不把设计文档当运行事实。

## 一、结论摘要

| 评分点 | 分值 | 核对结论 | 主要缺口 |
| --- | --- | --- | --- |
| 1 校内身份认证与准入 | 10 | 已补齐（本次修复） | 无真实邮件发信验证；现存 4 个非校内邮箱的成员账号仍可登录 |
| 2 代码发布 | 10 | 基本满足 | 网页上传不支持压缩包；简介必填仅为前端校验 |
| 3 代码更新与版本管理 | 10 | 满足（原生） | — |
| 4 审核流程链条 | 10 | 本次新增并实测通过 | 作者可在仓库设置里手动改公开，绕过发布审核 |
| 5 代码浏览与检索 | 10 | 满足（原生） | — |
| 6 协作功能 | 10 | 满足（原生） | — |
| 7 角色与权限管理 | 10 | 满足（原生 + 审核员=站点管理员） | 审核员目前等价于站点管理员，未做细粒度授权 |
| 8 页面设计与交互 | 10 | 基本满足 | 未做 1920×1080 / 1366×768 真实双分辨率截图核验 |
| 9 性能、稳定性与安全 | 10 | 基本满足 | HTTPS 为内部 CA 自签（浏览器警告）；未做现场 SQLi/XSS 注入实测 |
| 10 部署交付与文档 | 10 | 基本满足 | 现役服务器存在未入库前端源码（负责人决定暂不处理） |

## 二、逐条核对

### 1. 校内身份认证与准入（10 分）

| 细则 | 结论 | 证据 |
| --- | --- | --- |
| （1）注册或登录须通过校内身份认证或 `@whu.edu.cn` 邮箱验证（4 分） | 已实现域名白名单 | 现役 `.local/app.ini`：`[service] EMAIL_DOMAIN_ALLOWLIST = whu.edu.cn`、`DISABLE_REGISTRATION = false`、`REGISTER_EMAIL_CONFIRM = false`。库内 `happy@whu.edu.cn` 正常注册 |
| （2）校外邮箱注册与登录均被拒绝并给出文字提示（3 分） | 注册实测拒绝 | `POST /user/sign_up`（`rubest01@qq.com`）返回页面提示“您不能使用您的邮箱地址注册。”，数据库无新账号 |
| （3）未登录访问仓库页、代码页、下载链接被拦截并跳转登录（3 分） | 实测通过 | `REQUIRE_SIGNIN_VIEW = true` 后：仓库页 303、ZIP 303、`/explore/repos` 303、`git-upload-pack` 401、首页 200 |

**残余风险（需人工决定）**

- 未配置 SMTP（`[mailer] ENABLED = true` 但无 `FROM`/host），所以是**域名校验**而不是“收信点击验证”。若评委要求出示验证邮件，需接入校内邮件中继。
- 现存 4 个非 `whu.edu.cn` 邮箱账号（`admin@gmail.com`、`lyttaro@gmail.com`、`spacefly@163.com`、`qwqwq397@qq.com`）仍可登录。它们是成员账号；是否改绑校内邮箱需负责人确认。

### 2. 代码发布（10 分）

| 细则 | 结论 | 证据 |
| --- | --- | --- |
| （1）网页新建仓库，名称与简介必填，可选许可证与可见范围（3 分） | 满足（简介为前端必填） | 原生创建页有名称/可见性/许可证；`luojia-repositories.js` 现为简介加 `required` 并标注“（必填）” |
| （2）Git 命令行 HTTPS 或 SSH 推送（3 分） | HTTPS 满足 | `DISABLE_HTTP_GIT = false`；SSH 端口 2222 未对外发布，只能 HTTPS |
| （3）网页上传文件或压缩包（2 分） | 文件满足，压缩包不支持 | `[repository.upload] ENABLED = true`、单文件 100 MiB；Gitea 原生不支持 zip 解压发布 |
| （4）仓库主页显示目录并渲染 README（2 分） | 满足（原生） | — |

### 3. 代码更新与版本管理（10 分）

原生能力覆盖：git push / 网页在线编辑、完整提交历史（作者/时间/说明）、任意两次提交 diff、分支创建切换、Tag 与 Release。
未发现配置层面的阻断项。

### 4. 审核流程链条（10 分，本次新增）

新增同源服务 `services/review`（systemd `luojia-review.service`，Caddy 路由 `/review`、`/platform/api/v1/review`）。

| 细则 | 结论 | 证据 |
| --- | --- | --- |
| （1）四环节流程，未通过内容对其他用户不可见（3 分） | 已实现 | 新建仓库默认私有（`[repository] DEFAULT_PRIVATE = true`）；提交申请→待审核→通过/驳回→审核通过后自动转为公开。实测发布后 `repository.is_private = f` |
| （2）进度条/时间线显示当前环节与处理人、时间（3 分） | 已实现 | 页面顶部四环节进度条；记录详情按事件列出环节、处理人、时间 |
| （3）驳回必填意见，提交者可查看并修改后重新提交（2 分） | 已实现 | 无意见驳回返回 `REASON_REQUIRED`；重新提交后 `attempts=2`，事件链 `submitted → rejected → resubmitted` |
| （4）全部审核记录长期保存、可按仓库查询（2 分） | 已实现 | `integration` 库 `review` schema 两张表；`/platform/api/v1/review/repositories/{owner}/{name}/history` 返回该仓库全部记录 |

**实测流程**（2026-11-28，临时账号，测试后已清理）：

```
提交申请(201 pending) → 无意见驳回(400 REASON_REQUIRED) → 驳回(200 rejected, 意见可见)
→ 作者重新提交(201 attempts=2) → 审核通过(200 approved, published=true, 仓库转公开)
→ 事件链 [submitted, rejected, resubmitted, approved, published] → 按仓库查询返回 1 条完整记录
```

**绕过路径已封堵（2026-11-30）**

现役 `[repository] FORCE_PRIVATE = true`（Gitea 原生策略），实测：

| 行为 | 普通作者 | 审核员（站点管理员） |
| --- | --- | --- |
| 创建仓库时选择“公开” | 仍以私有创建 | 仍以私有创建 |
| `PATCH /api/v1/repos/{owner}/{repo}` 改公开 | **422** `cannot change private repository to public` | 200，可发布 |
| 仓库设置页 | 无“改为公开”控件，只有“设为私有” | 可改 |

因此“公开发布”只能由审核员在审核通过时触发（发布审核服务使用审核员本人令牌），作者无法自行绕过。
现役历史遗留的公开仓库（创建于该策略之前）保持原状，如需统一可执行一次性回收（见交付说明）。

**残余风险**

- 审核员 = Gitea 站点管理员，管理员理论上可手动改可见性（等同 rubric 中的管理员权限，不属于作者绕过）。
- 审核员尚无独立分组；若需要“审核员不是全站管理员”，要新增角色映射。

### 5–6. 代码浏览与检索、协作功能（各 10 分）

均由 Gitea 28.3.0 原生能力覆盖，现役实例未禁用相关单元（`DISABLED_REPO_UNITS` 为空）：行号与多语言高亮、
名称/简介搜索、语言与主题筛选、`git clone` 与 ZIP 下载、Issue 创建/评论/关闭、PR 创建/diff/合并、Fork、Star 计数。
核查方式为配置与接口行为，未逐项点击浏览器验收。

### 7. 角色与权限管理（10 分）

普通用户 / 仓库所有者 / 审核员（站点管理员）三类角色可见菜单不同：普通用户看不到“发布审核”工作台，管理员可见。
协作者添加与只读/可写授权、无权限推送拒绝均为 Gitea 原生；管理员后台可禁用账号、下架（归档）/删除仓库。

### 8. 页面设计与交互（10 分）

统一主题（`luojia-auto/light/dark` + 方舟像素字体 + 武大品牌资源）；首页→新建仓库 1 次点击（`+` 菜单）→ 表单页；
代码页 ≤2 次；审核进度页 1 次（导航“发布审核”）。发布审核页面提供加载中/空/失败三种明确状态，Gitea 原生提供成功/失败提示。
**未验证**：1920×1080 与 1366×768 的真实双分辨率浏览器截图核对（CSS 已做响应式收窄）。

### 9. 性能、稳定性与安全（10 分）

- 演示期间多次重启（Gitea、Caddy）后健康检查均 200，未见 5xx。
- 首页响应实测 0.02–0.09 s（同机 curl）。
- HTTPS 已启用（Caddy `tls internal`，内部 CA，证书 12 小时轮换）；密码与 Token 均哈希/加密存储。
- **残余**：内部 CA 未列入评委浏览器信任链，浏览器会提示证书不受信任；SQL 注入与 XSS 现场测试未执行（依赖 Gitea 原生防护与既有回归）。

### 10. 部署交付与文档（10 分）

| 细则 | 结论 | 说明 |
| --- | --- | --- |
| （1）校内可访问的线上演示地址（3 分） | 满足 | `https://121.199.46.119:18443/`，自签证书需点“继续访问” |
| （2）完整源代码与可复现部署文档（3 分） | 基本满足 | `infra/platform/README.md`、`infra/platform/repository-onboarding.md`、`docs/releases/single-server-demo/`；**但服务器上 `gitea-custom/frontend/`、`luojia-lfs.js`、`luojia-file-view.js` 未入库**（负责人已决定本轮不处理） |
| （3）用户使用说明覆盖注册登录/发布代码/更新代码/提交审核（2 分） | 本次补齐 | `docs/guides/user-guide.md` |
| （4）系统架构说明（技术选型、模块划分、数据库设计）（2 分） | 基本满足 | `docs/architecture/system.md` 覆盖选型与模块；数据库设计分散在各服务 README（C03/C04/C09/chat/review） |

## 三、本次改动清单

| 文件 | 用途 |
| --- | --- |
| `services/review/**` | 发布审核服务（页面、API、PostgreSQL 账本、systemd 单元、测试） |
| `infra/platform/review.compose.yaml` | Caddy 挂载审核套接字与开关的可选 overlay |
| `infra/platform/Caddyfile` | 增加 `/review` 与 `/platform/api/v1/review` 路由 |
| `infra/platform/gitea-custom/templates/custom/extra_links.tmpl` | 导航“发布审核”入口 |
| `infra/platform/gitea-custom/public/assets/luojia-repositories.js` | 新建仓库时简介必填 |
| `services/integration/luojia_gitea/client.py` | 新增 `set_repository_private()`（唯一允许的 PATCH，仅改可见性） |
| `docs/guides/user-guide.md` | 用户使用说明（评分点 10(3)） |

## 四、现场演示建议顺序

1. 未登录访问仓库链接 → 跳登录页（评分点 1(3)）。
2. 用非 `@whu.edu.cn` 邮箱注册 → 被拒并提示（评分点 1(2)）。
3. 登录后新建仓库（名称、简介必填）（评分点 2(1)）。
4. 网页/命令行推送代码，查看提交历史与 diff（评分点 2、3）。
5. 打开“发布审核”→ 提交申请 → 用管理员账号驳回（填意见）→ 作者查看意见并重新提交 → 管理员通过 → 仓库转公开（评分点 4）。
6. 仓库页展示目录与 README，clone 与 ZIP 下载（评分点 5）。
7. Issue / PR / Fork / Star（评分点 6）。
8. 成员权限与越权拒绝（评分点 7）。
