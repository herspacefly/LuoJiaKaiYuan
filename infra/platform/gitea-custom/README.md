# 珞珈开源界面层（Gitea custom 目录）

本目录以只读方式挂载为容器内 `/var/lib/gitea/custom`（见 `../compose.yaml`），用 Gitea 官方的 custom 机制替换外观，不修改上游代码。

## 内容

| 路径 | 作用 | 来源 |
| --- | --- | --- |
| `templates/home.tmpl` | 未登录首页及按需显示的 AI 聊天入口 | 手写 |
| `templates/user/auth/signin.tmpl`、`signup.tmpl`、`custom/auth_aside.tmpl` | 登录、注册页左右分栏 | 手写，表单仍用上游 `*_inner` 模板 |
| `templates/base/footer_content.tmpl` | 页脚（去掉 Powered by、版本号） | 由上游改写 |
| `templates/base/head_navbar.tmpl` | 导航栏，普通账号仪表板按需显示 AI 聊天入口 | 上游 28.3.0 副本，移除上游帮助链接并新增聊天入口 |
| `templates/explore/{navbar,repos,star_leaderboard}.tmpl` | 探索入口及 `/explore/repos?view=stars` 榜单，`scope=mine` 切换到个人榜 | 28.3.0 探索模板的局部定制 |
| `public/assets/{css,js}/luojia-star-leaderboard.*` | 榜单样式、排序与分页、立体领奖台和可拖动头像球 | 手写 |
| `templates/custom/header.tmpl`、`footer.tmpl` | 注入珞珈样式及仓库、同步、LFS、文件预览脚本 | 手写 |
| `public/assets/css/luojia.css`、`public/assets/js/luojia.js` | 全站样式与渐进增强动效（无 JS 也能正常显示） | 手写 |
| `public/assets/luojia-sync-fork.js` | 在有写权限的仓库页提供上游同步入口 | 手写，服务端仍负责权限复核和异步同步 |
| `public/assets/luojia-lfs.js` | 原生上传页的单文件/100 MB 限制、LFS 规则准备和简明提示 | 手写，仍由 Gitea API、权限和提交表单执行写入 |
| `public/assets/luojia-file-view.js` | 文件页的原件下载、PDF 内嵌预览、文本编辑入口和 Office 在线预览/编辑入口；Office 文件不进入 Gitea 原生文本编辑器 | 手写，使用固定到当前 commit 的 Gitea media API |
| `theme-overrides.json` | 浅色/深色主题配色（武大标准色与辅助色） | 手写 |
| `public/assets/css/theme-luojia-*.css`、`public/assets/img/**` | 主题文件、校徽/校训/辅助图形 SVG、favicon | `build.py` 生成 |

配套配置在 `../gitea.app.ini` 的 `[ui]`、`[ui.meta]`、`[other]`、`[i18n]` 段；`APP_NAME = 珞珈开源`。

## 重新生成

```bash
uv venv .venv && uv pip install --python .venv/bin/python pymupdf
.venv/bin/python build.py --brand <武大视觉识别素材目录> --gitea <与线上同版本的 gitea 二进制>
```

升级 Gitea 后必须用新版本二进制重跑 `--gitea`，并对比 `templates/base/head_navbar.tmpl` 及 `templates/explore/{navbar,repos}.tmpl` 与新版上游模板（`gitea embedded extract`）。修改 CSS/JS 后，在引用它的模板中递增 `?v=`，避免浏览器缓存。

## Star 排行榜部署与数据来源

通过现有 custom 挂载部署上表三个探索模板和两个榜单资产，Gitea 重启后加载模板。增量部署前保存已有同路径文件的备份，回滚时恢复原模板和资产，移除本次新增文件并重启 Gitea。无需数据库迁移或新增服务。

榜单使用 Gitea 同源 `GET /repo/search` 和当前网页会话。公开榜传 `private=false&is_private=false`，再排除内部仓库和 0 Star。个人榜以模板传入的登录用户 ID 查询 `private=true&exclusive=true&uid=…`，再校验仓库所有者。客户端按 ID 分页读取，按 Star 和完整仓库名排序，完整榜单从第 1 名开始，每页最多 20 条。读取量随该范围的仓库数增长，适用于目前的平台规模。页面不持久化个人榜数据。可见行按需读取原生仓库页简介、个人主页关注者数和仓库默认分支贡献者统计。贡献者仅展示站内账号，统计未就绪或当前会话无法读取时省略。

## 检查

`python3 -m unittest test_gitea_custom`（在 `infra/platform` 下运行）检查主题完整、引用资源存在、无开发标注、只读挂载和脚本 nonce；`node --test test_lfs_ui.cjs test_file_view_ui.cjs` 检查精确大小边界、LFS 文件判定、规则合并、文件上下文和固定版本下载地址。

榜单端到端检查使用 Gitea 28.3.0 隔离实例和 Playwright Chromium。以空数据库启动实例，挂载此 custom 目录，开启 `REQUIRE_SIGNIN_VIEW`。创建 `rankadmin`（管理员）、`rankalice`、`rankbob` 和 `rankcarol` 四个测试账号。前三个账号分别通过环境变量 `STAR_ADMIN_PASSWORD`、`STAR_ALICE_PASSWORD` 和 `STAR_BOB_PASSWORD` 提供密码。`rankcarol` 作为额外的提交作者，无需登录。设置 `STAR_TEST_URL` 为本机回环上的实例 URL、`STAR_TEST_SEED=1` 运行一次写入测试数据，重复验证时去掉 `STAR_TEST_SEED`。在可解析 `playwright` 且已安装其 Chromium 的环境中执行：

```bash
node infra/platform/test_star_leaderboard.cjs
```

`STAR_TEST_LIVE=1` 使用 `STAR_TEST_USER`、`STAR_TEST_PASSWORD` 登录线上做只读检查，测试输出会标记有无可点的审核进度明细。可选 `STAR_TEST_SCREENSHOTS` 指定本地截图目录。
