# 珞珈开源界面层（Gitea custom 目录）

本目录以只读方式挂载为容器内 `/var/lib/gitea/custom`（见 `../compose.yaml`），用 Gitea 官方的 custom 机制替换外观，不修改上游代码。

## 内容

| 路径 | 作用 | 来源 |
| --- | --- | --- |
| `templates/home.tmpl` | 未登录首页及按需显示的 AI 聊天入口 | 手写 |
| `templates/user/auth/signin.tmpl`、`signup.tmpl`、`custom/auth_aside.tmpl` | 登录、注册页左右分栏 | 手写，表单仍用上游 `*_inner` 模板 |
| `templates/base/footer_content.tmpl` | 页脚（去掉 Powered by、版本号） | 由上游改写 |
| `templates/base/head_navbar.tmpl` | 导航栏，普通账号仪表板按需显示 AI 聊天入口 | 上游 28.3.0 副本，移除上游帮助链接并新增聊天入口 |
| `templates/custom/header.tmpl` | 注入全站资源及账号设置页的密码控件（脚本带 CSP nonce） | 手写 |
| `templates/custom/password_visibility.tmpl`、`public/assets/{css,js}/luojia-password.*` | 账号设置页的密码显示切换与最小长度提示 | 手写，复用 Gitea 图标和翻译 |
| `public/assets/css/luojia.css`、`public/assets/js/luojia.js` | 全站样式与渐进增强动效（无 JS 也能正常显示） | 手写 |
| `theme-overrides.json` | 浅色/深色主题配色（武大标准色与辅助色） | 手写 |
| `public/assets/css/theme-luojia-*.css`、`public/assets/img/**` | 主题文件、校徽/校训/辅助图形 SVG、favicon | `build.py` 生成 |

配套配置在 `../gitea.app.ini` 的 `[ui]`、`[ui.meta]`、`[other]`、`[i18n]` 段；`APP_NAME = 珞珈开源`。

## 账号设置中的密码输入

打开「用户设置 → 账号 → 修改密码」。当前密码、新密码和确认新密码默认遮盖，点击各自的眼睛按钮可切换显示。新密码下方会在提交前提示最少 8 个字符。

提示使用 Gitea 28.3.0 的 `[security] MIN_PASSWORD_LENGTH` 默认值。部署配置调整此值时，同步更新 `templates/custom/password_visibility.tmpl` 和浏览器测试里的长度边界。Gitea 负责执行密码校验。部署时同步模板和资源到现有的 Gitea custom 挂载目录，重启 Gitea 以加载模板。

## 重新生成

```bash
uv venv .venv && uv pip install --python .venv/bin/python pymupdf
.venv/bin/python build.py --brand <武大视觉识别素材目录> --gitea <与线上同版本的 gitea 二进制>
```

升级 Gitea 后必须用新版本二进制重跑 `--gitea`，并对比 `templates/base/head_navbar.tmpl` 与新版上游模板（`gitea embedded extract`）。修改 CSS/JS 后递增 `custom/header.tmpl` 中的 `?v=`，避免浏览器缓存。

## 检查

`python3 -m unittest test_gitea_custom`（在 `infra/platform` 下运行）：主题完整、引用资源存在、无开发标注、只读挂载、脚本带 nonce。

`verify_password_browser.cjs` 使用 Playwright Chromium 验证独立切换、键盘操作、提交前提示和服务端长度边界。在隔离的 Gitea 实例创建一次性本地账号，将实例 URL、账号和初始密码分别通过 `PASSWORD_TEST_URL`、`PASSWORD_TEST_USER` 和 `PASSWORD_TEST_INITIAL` 注入环境，从 `infra/platform` 运行 `node verify_password_browser.cjs`。测试会用该账号提交一次无效密码和一次有效密码，并实际更换密码。重跑前重置测试账号的初始密码。
