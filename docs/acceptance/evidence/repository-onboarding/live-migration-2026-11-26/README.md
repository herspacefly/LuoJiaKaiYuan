# 现役外部仓库迁移复验

2026-11-26，Asia/Shanghai。用户确认服务器终端已能执行 GitHub clone，并授权继续使网页外部迁移可用。目标为现役 `https://121.199.46.119:18443/`，项目 `luojia-b02-a8a11e8d`。通过 Workbench 操作同一实例，未沿用 2026-11-24/25 的验收结果。

## 现状与处理范围

现役基础 Compose 已保留 Gitea 的 edge/data/ingress 网络，两个页面增强文件存在，配额及迁移配置继续生效。此次没有修改上游核心、扩大数据库端口、替换现有主题、关闭 TLS 校验或把本地代理公开到网络。

初次宿主机和容器 Git 探针均在 20 秒超时；随后二者 HTTPS 请求成功，容器默认 Git 与强制 HTTP/1.1 均可获取引用。完整 mirror clone 对 HTTP/2 和 HTTP/1.1 的对比又均出现超时，不能据此声称已找到协议特有故障，因此没有盲目改写 http.version。服务器已有 Mihomo，但其回环代理的显式 clone 也报 TLS 错误，未将其未经验证地接入 Gitea。网络仍有间歇性失败，成功验收不代表网络可靠性已获保证。

## 本次实际结果

- GitHub 原生迁移 API：公开 `octocat/Hello-World`，私有目标，非空、严格 Git 校验、全部 3 个分支/标签引用一致、匿名访问拒绝。
- 普通 Git 方式导入 GitLab：公开 `gitlab-examples/nodejs`，私有目标，非空、严格 Git 校验、全部 1 个引用一致、匿名访问拒绝。
- GitLab 原生适配器 API：同一公开 GitLab 示例源，严格 Git 校验及引用一致性通过。
- 回环 URL `http://127.0.0.1:3000/a/b.git` 被拒绝，没有放宽出站策略。
- 公网真实 Chromium：GitHub 原生登录、选择 GitHub 迁移、无源访问令牌的公开仓库导入、自动名称、手工名称保留、私有目标、单次点击及最终代码页显示通过。
- GitLab 网页：从原生迁移选择页按可见 GitLab 链接进入，随后单次点击、名称自动填充、私有目标和最终代码页通过。该次 Chromium 显式使用 HTTP/1.1，精确叶证书公钥仅在已验证 CA/名称后受信任；未使用全局忽略 HTTPS 错误。该结果不替代 GitLab 默认 HTTP/2 浏览器传输验收。
- 两个网页导入结果再经独立 Git 校验，全部 heads/tags 一致，见 browser-git-report.json。

API 的 HTTP 201 不是唯一判据，另用 `git fsck --full --strict` 和全部 heads/tags 的 OID 比对验证结果。测试没有执行来源仓库的脚本、构建或工作流。私有目标的访问拒绝不等于真实私有外部来源已验收；没有转交现有 GitHub OAuth 凭据给 Gitea，也没有测试用户的私有源。

## 保留的失败与修正

1. GitLab 最初采用其专用 `gitlab-org/gitlab-test` 夹具，导入返回 201，但其派生 commit-graph 时间校验报错。未放宽严格校验；换用普通 Node.js 示例源，随后成功。
2. 首次公网浏览器尝试在登录页等待超时；随后一次成功提交的 GitHub 网页任务因 `unexpected EOF` 失败，目标仍为空。使用新临时目标重新验收后成功，不删除或重试用户已有失败任务。
3. GitLab 网页探针最初错把来源编号 3 当成 GitLab，实际进入 Gitea 适配器，因错误 API 路径获得 403。此项是探针错误，不能作为 GitLab 故障；后续改为从原生选择页按可见的 GitLab 链接选择，避免猜测来源枚举。

服务端任务排查仅对本次临时账号的任务只读查询，未直接修改任务数据库，也未读取或公开用户迁移任务的凭据。公开仓库失败日志含外部防护页面时，只记录错误分类，不把整页挑战参数作为验收数据保存。

## 证据与收尾

| 范围 | 报告 |
| --- | --- |
| GitHub 与普通 Git 方式导入 GitLab | [api-final.json](api-final.json) |
| GitLab 原生迁移 API | [gitlab-native-report.json](gitlab-native-report.json) |
| GitHub 网页完成 | [browser-final.json](browser-final.json) |
| GitLab 网页完成（HTTP/1.1） | [browser-gitlab-http1.json](browser-gitlab-http1.json) |
| 两个网页结果的 Git 完整性及引用 | [browser-git-report.json](browser-git-report.json) |
| GitLab 初始夹具失败 | [api-report.json](api-report.json) |
| 浏览器加载失败与 GitHub TLS EOF | [browser-report.json](browser-report.json)、[browser-diagnostic.json](browser-diagnostic.json) |
| GitLab 探针选错来源及修正后的登录超时 | [browser-gitlab.json](browser-gitlab.json)、[browser-gitlab-final.json](browser-gitlab-final.json) |
| Git 协议对比超时 | [clone-protocol-report.json](clone-protocol-report.json) |
| 清理与最终健康 | [cleanup-report.json](cleanup-report.json)、[final-health.json](final-health.json) |

9 个临时仓库和 1 个临时普通账号均已删除，令牌撤销，服务端及本地临时凭据文件已删除。Gitea/PostgreSQL/Caddy 均健康，HTTPS 健康检查 200，三项数量上限仍为 -1；用户现有仓库和失败任务未变。私有维护记录保留在服务器 /opt/luojia/github-migration-20261126，敏感文件未进入 Git。

本次没有新增生产配置或核心代码部署；现役功能在用户调整网络后经实际验证可用。相关命令为 Workbench exec 执行临时普通账号官方 CLI、POST /api/v1/repos/migrate、GET 私库、全部 heads/tags 对照、git fsck --full --strict，以及本地 Node/Playwright 访问公网 HTTPS。所有账号与令牌只经私有文件和进程标准输入传递，不复制命令中的真实凭据。

## 用户操作与边界

登录后进入右上角“＋ → 迁移仓库”，选择来源，粘贴 HTTPS clone 地址，确认所有者和可见性，点击“一键迁移仓库”。普通 Git 兼容方式支持导入其他可达平台的代码、分支及标签；平台特有 Issues/PR 等额外元数据的权限与兼容性另行验证，不承诺完整复制。

公开源无需 GitHub Token。私有 GitHub 来源须在高级选项填写有权读取该仓库的短期 Token，并勾选目标为私有；令牌不能发送到聊天或嵌入 URL。完成一次性迁移后撤销令牌。网络若再次出现 TLS EOF/超时，应先核对容器完整 clone，保留失败任务，不把空占位当成功。

本次不宣称任意导入仓库已通过 secret/SAST/SCA、可信发布或全部 GitHub 功能验收。
