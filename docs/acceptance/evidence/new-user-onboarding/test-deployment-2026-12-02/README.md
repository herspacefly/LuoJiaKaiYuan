# 新用户引导测试站部署记录

日期：2026-12-02（Asia/Shanghai）

状态：测试站部署完成；用户确认进入合并准备，等待非作者评审

## 部署对象

- 来源分支：`codex/new-user-onboarding-20261202`
- 来源提交：`81c29f4`
- 测试站：`https://121.199.46.119:18443/`
- ECS 实例：`i-bp1cgu6q2xx1uelxxn18`
- 现役平台目录：`/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform`
- Compose 项目：`luojia-b02-a8a11e8d`

本次只更新 Gitea 自定义界面中的新手引导资源和必要目标标记，未合并远端默认分支，未修改数据库、账号、仓库数据卷、Caddy、OnlyOffice 或业务配置。

## 部署前核对

部署前通过 Workbench CLI 只读核对：

- Gitea、Caddy、PostgreSQL、Office 和 Document Server 均为 `healthy`；
- `gitea-custom` 以只读方式整体挂载到 `/var/lib/gitea/custom`；
- 现役目录与项目历史记录一致；
- 新增的 `luojia-onboarding.js` 和 `luojia-onboarding.css` 尚不存在；
- 6 个待修改现役文件的 SHA-256 与部署脚本锁定值一致。

差异审查发现服务器上的 `header.tmpl` 和 `footer.tmpl` 含有当前分支尚未纳入的后续功能：密码可见性模板、Awards 脚本、同步脚本 CSP nonce 和较新的缓存版本。因此没有使用仓库文件整份覆盖，而是在现役模板上只合入引导 CSS/JS 引用，并保留上述内容。

## 实际变更

更新 6 个现有文件：

- `gitea-custom/templates/base/head_navbar.tmpl`
- `gitea-custom/templates/custom/header.tmpl`
- `gitea-custom/templates/custom/footer.tmpl`
- `gitea-custom/public/assets/luojia-repositories.js`
- `gitea-custom/public/assets/luojia-lfs.js`
- `gitea-custom/public/assets/luojia-file-view.js`

新增 2 个文件：

- `gitea-custom/public/assets/luojia-onboarding.js`
- `gitea-custom/public/assets/css/luojia-onboarding.css`

缓存版本更新为 `20261202-onboarding1`，并重建 Gitea 容器使模板生效。没有使用 `--remove-orphans`，Office 和 Document Server 容器保持运行。

部署前文件保存在服务器私有备份目录：

`/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/.local/onboarding-backup-20261202T125326Z`

该目录包含部署前/后的摘要与无敏感信息的部署回执；不提交服务器私有备份内容。

## 实际验证结果

| 检查 | 结果 | 实际范围 |
| --- | --- | --- |
| 候选包与 8 个文件摘要 | PASS | 部署前逐文件 SHA-256 校验 |
| 现役文件并发变更保护 | PASS | 6 个原文件摘要与预检值一致才允许替换 |
| Gitea 重建 | PASS | `--no-deps --force-recreate --pull never --wait` |
| Gitea 健康 | PASS | 重建后容器为 `healthy` |
| 其他平台服务 | PASS | Caddy、PostgreSQL、Office、Document Server 保持 `healthy` |
| 公共 JS/CSS | PASS | 经现役 HTTPS 入口读取的内容摘要与部署候选一致 |
| 首页资源引用 | PASS | HTML 包含新 CSS/JS 的缓存版本引用 |
| 启动后模板致命错误 | PASS | 近期日志无 `panic`、`fatal`、模板渲染错误 |
| 新账号完整引导 | 用户确认可进入合并准备 | 未提供逐步骤截图或结构化记录，不扩写为独立自动化证据 |
| 人工体验结论 | PASS | 用户于 2026-12-02 表示“做的不错”并要求提交 PR、准备合并 |

公共资源验证使用 `curl -k` 仅核对已知测试站入口返回的应用内容和摘要，不把它当作新的 TLS 信任验收；现役证书的历史验证范围仍以原部署证据为准。

## 过程中保留的失败事实

- Workbench 同时下载多个小文件时，部分 OSS 中转请求超时；没有修改服务器。改为顺序下载关键模板并使用单一校验压缩包。
- 第一次执行部署脚本时填写了错误的脚本 SHA-256，预检在任何文件替换和服务重启前拒绝执行；随后确认服务器仍为原状态，使用正确摘要重新执行。
- 首次部署后验证命令使用了不兼容的 `printf` 参数而提前退出；第二次日志管道条件写反导致误报失败。两次均为只读验证命令问题，修正后文件摘要、资源引用、服务健康和日志检查通过。

## 用户验收步骤

1. 使用新注册账号登录，选择“从来没有”。
2. 确认页面变暗，右上角“＋”被高亮且仍可点击。
3. 按提示创建带 README 的私有仓库；先漏填一次必填项，确认教学不误跳步。
4. 上传一个不超过 100 MB 的文件，填写版本说明并保存。
5. 打开文件，确认可以找到预览或编辑入口。
6. 查看提交历史，确认能理解作者、时间和版本说明。
7. 从头像菜单打开“帮助与新手引导”，测试关闭、重新开始和跳过。
8. 刷新页面检查步骤续接；缩窄窗口检查提示卡保持可见。

用户已明确授权进入合并准备，`acceptance_ready=true`。PR 仍需通过非作者评审后再合并；本记录只保留用户实际给出的整体结论，不虚构逐步骤截图或额外验收数据。
