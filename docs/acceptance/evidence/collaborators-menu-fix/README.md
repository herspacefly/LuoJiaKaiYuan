# 协作者权限菜单修复

Gitea 的协作者设置页加载独立样式，避免卡片裁剪权限菜单。添加、改权和移除确认由原生页面处理。

2026-12-03 已部署提交 `34e054d` 的样式和模板引用。发布前备份了线上模板，发布后核验网站健康、登录页及样式文件。公开样式的 SHA-256 为 `7afc34e35ac2d47a098229b98def3e9509ad8baba1ac42dc2a6878795c798b39`。真实账号的线上交互由用户体验确认。

在仓库根目录运行以下命令，使用旧样式快照复现裁剪，再验证修复后的三个菜单项在 375、768、1280 像素宽度下可点选。输出位于 `.local/collaborators/menu-regression/`。

```bash
npm ci --prefix tests/e2e/collaborators --ignore-scripts
tests/e2e/collaborators/node_modules/.bin/playwright install chromium
node tests/e2e/collaborators/menu.cjs
```
