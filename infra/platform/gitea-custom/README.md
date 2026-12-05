# 珞珈开源界面层（Gitea custom 目录）

本目录以只读方式挂载为容器内 `/var/lib/gitea/custom`（见 `../compose.yaml`），用 Gitea 官方的 custom 机制替换外观，不修改上游代码。

## 内容

| 路径 | 作用 | 来源 |
| --- | --- | --- |
| `templates/home.tmpl`、`public/assets/js/luojia.js` | 原版访客首页、仓库搜索与展示 | 手写，搜索表单在 JavaScript 关闭时仍可提交 |
| `templates/user/auth/signin.tmpl`、`signup.tmpl`、`custom/auth_aside.tmpl` | 登录与注册保留原有分栏及 `luojia.css` 样式 | 手写，表单使用上游 `*_inner` 模板 |
| `templates/base/footer_content.tmpl` | 页脚（去掉 Powered by、版本号） | 由上游改写 |
| `templates/base/head_navbar*.tmpl`、`templates/user/dashboard/dashboard.tmpl` | 中文导航、仓库搜索和登录后的协作工作台 | 在 Gitea 28.3.0 模板上扩展，保留原生仓库列表、活动流和权限判断 |
| `templates/custom/header.tmpl`、`footer.tmpl` | 注入珞珈样式及仓库、同步、LFS、文件预览和新手引导脚本，挂载全站 AI 侧栏 | 手写 |
| `templates/custom/password_visibility.tmpl`、`public/assets/{css,js}/luojia-password.*` | 账号设置页的密码显示切换与最小长度提示 | 手写，复用 Gitea 图标和翻译 |
| `public/assets/js/luojia-assistant.js`、`public/assets/css/luojia-assistant.css` | Gitea、发布审核和 Office 共用的 AI 侧栏，按本次 Gitea 登录身份复核聊天账号 | 手写 |
| `public/assets/css/luojia-ui.css`、`luojia-shell.css` | 主站和独立服务使用的浅色与深色变量、登录后的基础控件 | 手写 |
| `public/assets/css/luojia-native.css`、`templates/explore/navbar.tmpl` | 仓库、问题、合并请求、探索、设置和通知的内容布局 | 保留原生筛选和表单；登录后在探索类别间切换时保留查询 |
| `public/assets/css/luojia-workspace.css`、`public/assets/js/luojia-workspace.js` | 顶栏、工作台、首页 AI 对话与完整 AI 工作台入口 | AI 对话使用同源聊天面板并核对当前账号 |
| `templates/user/dashboard/work_items.tmpl`、`public/assets/js/luojia-work-items.js` | 个人工作台上的开放问题与 PR | 从当前账号可访问的 Gitea 原生列表载入 |
| `templates/user/dashboard/contributions.tmpl`、`public/assets/js/luojia-contributions.js` | 工作台左栏的贡献记录 | 复用 Gitea 的贡献统计和日期筛选，一次显示约三个月，可切换过去一年的日期范围 |
| `options/locale/locale_zh-CN.json` | 简体中文工作台、问题、合并请求与发布的术语 | 从部署版本的 Gitea 完整中文词库生成，保留其余翻译，见 `options/locale/LICENSE.gitea` |
| `public/assets/js/luojia-repo-review.js`、`public/assets/css/luojia-repo-review.css` | 仓库内申请发布审核 | 通过审核服务验证仓库、授权、提交 SHA 和 AI 审核同意 |
| `templates/explore/{navbar,repos,star_leaderboard}.tmpl` | 探索入口及 `/explore/repos?view=stars` 榜单，`scope=mine` 切换到个人榜 | 28.3.0 探索模板的局部定制 |
| `public/assets/{css,js}/luojia-star-leaderboard.*` | 榜单样式、排序与分页、立体领奖台和可拖动头像球 | 手写 |
| `public/assets/luojia-sync-fork.js` | 在有写权限的仓库页提供上游同步入口 | 手写，服务端仍负责权限复核和异步同步 |
| `public/assets/luojia-lfs.js` | 原生上传页的单文件/100 MB 限制、LFS 规则准备和简明提示 | 手写，仍由 Gitea API、权限和提交表单执行写入 |
| `public/assets/luojia-file-view.js` | 文件页的图片缩放/旋转、文本编辑入口，以及当前页面内统一的 DOCX/XLSX/PPTX/PDF 查看与编辑器；提供返回文件列表，并把下载、历史和原生低频操作整理为简洁操作栏 | 手写，使用固定到当前 commit 的 Gitea media API；文档 iframe 只加载同源受控入口，二进制文档不进入原生文本编辑器 |
| `public/assets/luojia-onboarding.js`、`public/assets/css/luojia-onboarding.css` | 登录后的经验选择、跨页面新手教学、目标高亮、帮助抽屉、跳过与重播；进度只保存在当前浏览器 | 手写，渐进增强且不采集仓库内容 |
| `public/assets/css/luojia-collaborators-menu-fix.css` | 修复协作者权限菜单裁剪 | 仅在协作者设置页加载，添加、改权和移除确认沿用 Gitea 原生交互 |
| `theme-overrides.json` | 浅色/深色主题配色（武大标准色与辅助色） | 手写 |
| `public/assets/css/theme-luojia-*.css`、`public/assets/img/**` | 主题文件、校徽/校训/辅助图形 SVG、favicon | `build.py` 生成 |

配套配置在 `../gitea.app.ini` 的 `[ui]`、`[ui.meta]`、`[other]`、`[i18n]` 段；`APP_NAME = 珞珈开源`。

## 重新生成

```bash
uv venv .venv && uv pip install --python .venv/bin/python pymupdf
.venv/bin/python build.py --brand <武大视觉识别素材目录> --gitea <与线上同版本的 gitea 二进制>
```

升级 Gitea 后必须用新版本二进制重跑 `--gitea`，并对比 `templates/base/head_navbar.tmpl` 及 `templates/explore/{navbar,repos}.tmpl` 与新版上游模板（`gitea embedded extract`）。仅更新简体中文词库时传 `--gitea <gitea 二进制> --locale-only`，部署后重启 Gitea 重新加载词库。修改 CSS/JS 后，在引用它的模板中递增 `?v=`，避免浏览器缓存。

## Star 排行榜部署与数据来源

通过现有 custom 挂载部署上表三个探索模板和两个榜单资产，Gitea 重启后加载模板。增量部署前保存已有同路径文件的备份，回滚时恢复原模板和资产，移除本次新增文件并重启 Gitea。无需数据库迁移或新增服务。

榜单使用 Gitea 同源 `GET /repo/search` 和当前网页会话。公开榜传 `private=false&is_private=false`，再排除内部仓库和 0 Star。个人榜以模板传入的登录用户 ID 查询 `private=true&exclusive=true&uid=…`，再校验仓库所有者。客户端按 ID 分页读取，按 Star 和完整仓库名排序，完整榜单从第 1 名开始，每页最多 20 条。读取量随该范围的仓库数增长，适用于目前的平台规模。页面不持久化个人榜数据。可见行按需读取原生仓库页简介、个人主页关注者数和仓库默认分支贡献者统计。贡献者仅展示站内账号，统计未就绪或当前会话无法读取时省略。

## 账号设置中的密码输入

打开「用户设置 → 账号 → 修改密码」。当前密码、新密码和确认新密码默认遮盖，点击各自的眼睛按钮可切换显示。新密码下方会在提交前提示最少 8 个字符。

提示使用 Gitea 28.3.0 的 `[security] MIN_PASSWORD_LENGTH` 默认值。部署配置调整此值时，同步更新 `templates/custom/password_visibility.tmpl` 和浏览器测试里的长度边界。Gitea 负责执行密码校验。部署时同步模板和资源到现有的 Gitea custom 挂载目录，重启 Gitea 以加载模板。

## 检查

`python3 -m unittest test_gitea_custom`（在 `infra/platform` 下运行）检查主题完整、引用资源存在、无开发标注、只读挂载、引导目标和脚本 nonce。设置项目测试依赖后运行 `node --test test_workspace_ui.cjs test_work_items_ui.cjs test_contributions_ui.cjs test_onboarding_ui.cjs test_repository_ui.cjs test_lfs_ui.cjs test_file_view_ui.cjs`，覆盖工作台分栏、问题筛选、贡献日期筛选、搜索快捷键、全站入口、首次显示、用户状态隔离、跨页续接、缺目标降级、仓库创建、LFS 边界和文件上下文。

在隔离实例用普通、管理员及需修改密码的测试账号检查导航。在桌面检查访客首页、账号入口、工作台、仓库文件、问题和 PR Diff、探索、设置及通知。先验证工作台内授权及发消息，再切换到完整 AI 工作台并打开刚才的对话。打开主站右侧助手后验证主界面仍可操作，收起后恢复宽度。

协作者菜单的浏览器回归使用曾导致裁剪的样式快照。复测命令及上线记录见[菜单修复验收](../../../docs/acceptance/evidence/collaborators-menu-fix/README.md)。

现役实例若有额外的密码显示、榜单或荣誉入口，发布时按文件比较现役 custom 目录与待发布版本，并将相关模板钩子合入候选目录。重新加载模板后核对上述入口和静态资源，再确认部署完成。

榜单端到端检查使用 Gitea 28.3.0 隔离实例和 Playwright Chromium。以空数据库启动实例，挂载此 custom 目录，开启 `REQUIRE_SIGNIN_VIEW`。创建 `rankadmin`（管理员）、`rankalice`、`rankbob` 和 `rankcarol` 四个测试账号。前三个账号分别通过环境变量 `STAR_ADMIN_PASSWORD`、`STAR_ALICE_PASSWORD` 和 `STAR_BOB_PASSWORD` 提供密码。`rankcarol` 作为额外的提交作者，无需登录。设置 `STAR_TEST_URL` 为本机回环上的实例 URL、`STAR_TEST_SEED=1` 运行一次写入测试数据，重复验证时去掉 `STAR_TEST_SEED`。在可解析 `playwright` 且已安装其 Chromium 的环境中执行：

```bash
node infra/platform/test_star_leaderboard.cjs
```

`STAR_TEST_LIVE=1` 使用 `STAR_TEST_USER`、`STAR_TEST_PASSWORD` 登录线上做只读检查，测试输出会标记有无可点的审核进度明细。可选 `STAR_TEST_SCREENSHOTS` 指定本地截图目录。

`verify_password_browser.cjs` 使用 Playwright Chromium 验证独立切换、键盘操作、提交前提示和服务端长度边界。在隔离的 Gitea 实例创建一次性本地账号，将实例 URL、账号和初始密码分别通过 `PASSWORD_TEST_URL`、`PASSWORD_TEST_USER` 和 `PASSWORD_TEST_INITIAL` 注入环境，从 `infra/platform` 运行 `node verify_password_browser.cjs`。测试会用该账号提交一次无效密码和一次有效密码，并实际更换密码。重跑前重置测试账号的初始密码。
