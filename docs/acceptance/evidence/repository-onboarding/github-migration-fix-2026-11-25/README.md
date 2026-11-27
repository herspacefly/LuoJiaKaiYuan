# GitHub 迁移 DNS 故障修复

2026-11-25（Asia/Shanghai），按用户授权检查现役 ECS。范围是迁移网络故障和已部署页面增强的丢失；不删除用户源仓库、失败任务或同名占位。

## 已确认原因与变更

现役 Gitea 最近一次重建只使用基础 Compose，实际仅连接内部 edge/data 网络，没有默认路由。宿主机能解析 api.github.com，容器解析失败，复现用户截图的 Docker DNS 错误。将现役基础 compose.yaml 的 Gitea 网络列表持久调整为 edge/data/ingress，并向运行容器附加项目已有 ingress 网络；数据库、代理、镜像、端口及卷不变。修复后容器内域名解析、默认路由及校验 TLS 的公开 GitHub API 请求通过。

后续真实页面复验发现 custom 目录已不含已合并 PR 的两个页面文件。按合并提交 a81a0e97dc25df826b1ad9e60d82080a70499e9c 恢复 public/assets/luojia-repositories.js 与 templates/custom/footer.tmpl，原有 55 个主题文件逐文件摘要不变，重启 Gitea 后 HTTPS 健康检查通过。没有覆盖主题目录。

服务器私有备份及维护记录：/opt/luojia/github-migration-fix-20261124T141159Z。私有配置与临时凭据不进入 Git。报告的 UTC 时间保留原值。

## 验证范围

- 本地 Python：160 项中 148 通过、12 跳过，见 unit-tests.txt；跳过项不记通过。
- 本地 DOM 页面逻辑：5 项通过；Python/Node 语法及 git diff --check 通过。
- 扩展隔离验收工具，允许 --migration-service github 明确选择 GitHub 原生适配器，默认仍为普通 Git；测试选择私有目标。
- 隔离 PostgreSQL 验收此次在 public-github-migration 阶段失败，后续浏览器阶段没有执行，见 isolated-attempt.json。不能沿用旧的 33 项结果声称本次通过。
- 公网真实 Chromium：曾成功登录并确认 GitHub 原生表单，但当时缺少增强文件。文件恢复后的尝试在登录页加载超时，见 browser-attempt.json；未证明本次浏览器迁移完成。
- 原生迁移 API 初次验收请求误用数值 service，服务正确返回 422；调整为字符串 github 后请求在 120 秒时发生 UPSTREAM_TIMEOUT，没有记成功。容器内公开来源 git ls-remote 在 25 秒超时，见 git-network-report.json；与此同时 GitHub API HTTPS 仍返回 200，见 network-final.json。DNS 恢复没有解决全部 Git 拉取连通性。
- 用户指定的私有 GitHub 来源没有提供限定仓库的临时读取令牌，未进行真实私源迁移。不得将公开源测试或 DNS 修复描述成私源迁移验收。

## 后续状态

2026-11-26 用户调整服务器网络后，已重新完成 GitHub/GitLab 原生迁移 API 、GitHub 网页真实迁移及 GitLab 网页 HTTP/1.1 传输验收，见[后续现役复验](../live-migration-2026-11-26/README.md)。本记录的失败与当时未完成项保留为历史结果，不由后续成功改记。

## 使用与恢复

私有源需自行在 GitHub 生成限定该仓库、Contents 只读的短期 fine-grained PAT，在本站迁移表单的高级选项填写 Access Token，并勾选目标仓库为私有。只迁移代码时不勾选额外元数据项目。旧失败任务不会自动获得新凭据；若旧占位占用名称，使用新目标名称，不自动删库。一次性迁移成功后撤销令牌。

回退网络变更可恢复私有备份 compose.yaml.before 并断开此次 ingress 附加，届时公网迁移会再次不可用；页面回退仅移除本次恢复的两个文件并重启 Gitea。保留全部数据卷、现有主题和用户仓库。未运行故障回退演练。

临时测试仓库 1 个、临时普通账号 1 个已删除，测试令牌撤销、服务端及本地临时凭据文件删除，见 cleanup-report.json。没有删除用户资源。实际迁移与公网浏览器验收尚未通过；需继续解决服务器至 GitHub 的 Git 拉取连接，可配置项目可信的出站代理后再复测，不能使用来历不明的公共代理传送私库令牌。
