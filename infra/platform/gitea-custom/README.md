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
| `public/assets/js/luojia-assistant.js`、`public/assets/css/luojia-assistant.css` | Gitea、发布审核和 Office 共用的 AI 侧栏，按本次 Gitea 登录身份复核聊天账号 | 手写 |
| `public/assets/css/luojia-ui.css`、`luojia-shell.css` | 主站和独立服务使用的浅色与深色变量、登录后的基础控件 | 手写 |
| `public/assets/css/luojia-native.css`、`templates/explore/navbar.tmpl` | 仓库、议题、合并请求、探索、设置和通知的内容布局 | 保留原生筛选和表单；登录后在探索类别间切换时保留查询 |
| `public/assets/css/luojia-workspace.css`、`public/assets/js/luojia-workspace.js` | 顶栏、工作台、首页 AI 对话与完整 AI 工作台入口 | AI 对话使用同源聊天面板并核对当前账号 |
| `templates/user/dashboard/work_items.tmpl`、`public/assets/js/luojia-work-items.js` | 个人工作台上的开放议题与 PR | 从当前账号可访问的 Gitea 原生列表载入 |
| `public/assets/js/luojia-repo-review.js`、`public/assets/css/luojia-repo-review.css` | 仓库内申请发布审核 | 通过审核服务验证仓库、授权、提交 SHA 和 AI 审核同意 |
| `public/assets/luojia-sync-fork.js` | 在有写权限的仓库页提供上游同步入口 | 手写，服务端仍负责权限复核和异步同步 |
| `public/assets/luojia-lfs.js` | 原生上传页的单文件/100 MB 限制、LFS 规则准备和简明提示 | 手写，仍由 Gitea API、权限和提交表单执行写入 |
| `public/assets/luojia-file-view.js` | 文件页的原件下载、PDF 内嵌预览、文本编辑入口和 Office 在线预览/编辑入口；Office 文件不进入 Gitea 原生文本编辑器 | 手写，使用固定到当前 commit 的 Gitea media API |
| `public/assets/luojia-onboarding.js`、`public/assets/css/luojia-onboarding.css` | 登录后的经验选择、跨页面新手教学、目标高亮、帮助抽屉、跳过与重播；进度只保存在当前浏览器 | 手写，渐进增强且不采集仓库内容 |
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

在隔离实例用普通、管理员及需修改密码的测试账号检查导航。在桌面检查访客首页、账号入口、工作台、仓库文件、议题和 PR Diff、探索、设置及通知。先验证工作台内授权及发消息，再切换到完整 AI 工作台并打开刚才的对话。打开主站右侧助手后验证主界面仍可操作，收起后恢复宽度。

现役实例若有额外的密码显示、榜单或荣誉入口，发布时按文件比较现役 custom 目录与待发布版本，并将相关模板钩子合入候选目录。重新加载模板后核对上述入口和静态资源，再确认部署完成。
