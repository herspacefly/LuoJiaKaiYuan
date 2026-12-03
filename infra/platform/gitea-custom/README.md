# 珞珈开源界面层（Gitea custom 目录）

本目录以只读方式挂载为容器内 `/var/lib/gitea/custom`（见 `../compose.yaml`），用 Gitea 官方的 custom 机制替换外观，不修改上游代码。

## 内容

| 路径 | 作用 | 来源 |
| --- | --- | --- |
| `templates/home.tmpl`、`public/assets/js/luojia-public.js` | 公开首页、仓库搜索快捷键与最近更新的公开仓库 | 手写，搜索表单在 JavaScript 关闭时仍可提交 |
| `templates/user/auth/signin.tmpl`、`signup.tmpl`、`custom/auth_aside.tmpl` | 登录与注册保留原有分栏及 `luojia.css` 样式 | 手写，表单使用上游 `*_inner` 模板 |
| `templates/base/footer_content.tmpl` | 页脚（去掉 Powered by、版本号） | 由上游改写 |
| `templates/base/head_navbar*.tmpl`、`templates/user/dashboard/dashboard.tmpl` | 中文导航、仓库搜索和登录后的协作工作台 | 在 Gitea 28.3.0 模板上扩展，保留原生仓库列表、活动流和权限判断 |
| `templates/custom/header.tmpl`、`footer.tmpl` | 注入珞珈样式及仓库、同步、LFS、文件预览和新手引导脚本，挂载全站 AI 侧栏 | 手写 |
| `public/assets/js/luojia-assistant.js`、`public/assets/css/luojia-assistant.css` | Gitea、发布审核和 Office 共用的 AI 侧栏，按本次 Gitea 登录身份复核聊天账号 | 手写 |
| `public/assets/css/luojia-ui.css`、`luojia-shell.css` | 主站和独立服务使用的浅色与深色设计变量、主站基础控件与首页 | 手写 |
| `public/assets/css/luojia-native.css`、`templates/explore/navbar.tmpl` | 仓库、议题、合并请求、探索、设置和通知的内容布局 | 手写，保留原生列表、筛选和表单 |
| `public/assets/css/luojia-workspace.css`、`public/assets/js/luojia-workspace.js` | 顶栏、移动端菜单和工作台布局 | 手写 |
| `public/assets/luojia-sync-fork.js` | 在有写权限的仓库页提供上游同步入口 | 手写，服务端仍负责权限复核和异步同步 |
| `public/assets/luojia-lfs.js` | 原生上传页的单文件/100 MB 限制、LFS 规则准备和简明提示 | 手写，仍由 Gitea API、权限和提交表单执行写入 |
| `public/assets/luojia-file-view.js` | 文件页的原件下载、PDF 内嵌预览、文本编辑入口和 Office 在线预览/编辑入口；Office 文件不进入 Gitea 原生文本编辑器 | 手写，使用固定到当前 commit 的 Gitea media API |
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

升级 Gitea 后必须用新版本二进制重跑 `--gitea`，并对比 `templates/base/head_navbar.tmpl` 与新版上游模板（`gitea embedded extract`）。修改 CSS/JS 后递增 `custom/header.tmpl` 中的 `?v=`，避免浏览器缓存。

## 检查

`python3 -m unittest test_gitea_custom`（在 `infra/platform` 下运行）检查主题完整、引用资源存在、无开发标注、只读挂载、引导目标和脚本 nonce。设置项目测试依赖后运行 `node --test test_workspace_ui.cjs test_onboarding_ui.cjs test_repository_ui.cjs test_lfs_ui.cjs test_file_view_ui.cjs`，覆盖搜索快捷键、全站入口、首次显示、用户状态隔离、跨页续接、缺目标降级、仓库创建、LFS 边界和文件上下文。

在隔离实例用普通、管理员及需修改密码的测试账号检查导航。在桌面与窄屏检查公开首页、登录注册、工作台、仓库文件、议题和 PR Diff、探索、账号设置及通知。切换浅色与深色主题，检查菜单和搜索焦点可见、表格可读，长代码在自己的容器内滚动。

协作者页面可用 `python3 tests/integration/personal_collaborators/run.py --allow-disposable-write --suite browser --report .local/collaborators-browser.json` 在临时 Gitea 实例复测。浏览器依赖由 `tests/e2e/collaborators/package-lock.json` 锁定。

现役实例若有额外的密码显示、榜单或荣誉入口，发布时按文件比较现役 custom 目录与待发布版本，并将相关模板钩子合入候选目录。重新加载模板后核对上述入口和静态资源，再确认部署完成。
