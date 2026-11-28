# PR #47 / #48 现役部署验收

2026-11-28，依据用户“把 PR #47和PR #48的代码实际部署到服务器”的明确授权，通过 Workbench 在 ECS `i-bp1cgu6q2xx1uelxxn18` 完成部署。站点为 `https://121.199.46.119:18443/`。应用代码采用已合并的 `1d0c69e`，包含 PR #47 的 `b1fda16` 与 PR #48 的最终实现；没有把未合并 PR 当默认分支内容，没有操作其他工作副本的改动。

结果：PR #47 导入核心在现役容器中实际调用成功；PR #48 的项目页按钮、POST、持久队列、独立Worker、Git操作和GET轮询已完整接入。现役真实浏览器验证成功合并与冲突中止，保留原主题、LFS和文件预览脚本。**源是实际公开的 GitHub 仓库，不是本地协议替身。** 用户明确没有专用私库及PAT，所以真实私源认证/SSO仍为NOT_RUN。

PR #47 本身不提供新网页接口：本次将其核心模块安装进仓库服务镜像，并用一次性私有目标库实际执行 `import_repository()`；站点网页迁移继续走现有Gitea原生表单与授权。PR #48 的同步网页确实调用本次新API，不把复制文件当作功能上线。

## 实际验证

| 范围 | 结果及证据 |
| --- | --- |
| 镜像内权限、队列、真实Git单元回归 | PASS：22项，[container-unit-tests.txt](container-unit-tests.txt) |
| Compose健康探针解析、服务隔离及并行修改保护 | PASS：2项，[deployment-tests.txt](deployment-tests.txt) |
| jsdom 页面逻辑 | PASS：11项，命令同服务README；既有业务脚本没有修改 |
| 现役普通用户、PR47实际公开源导入、原生迁移来源记录、同步种子准备 | PASS：7项，[seed-results.json](seed-results.json) |
| 现役 Chromium → 原生登录 → 按钮/授权 → API → 队列 → Worker → 真实GitHub | PASS：8项，两次点击各单次POST，9次轮询，[browser-live.json](browser-live.json) |
| 成功结果 | 新合并commit的parents同时包含原平台commit和真实上游HEAD，保留双方历史；[成功截图](live-sync-clean.png) |
| 冲突结果 | MERGE_CONFLICT，目标分支OID未变，`target_may_have_changed=false`；[冲突截图](live-sync-conflict.png) |
| Worker终态 | 成功/冲突两任务的凭据密文NULL、工作目录删除，[worker-results.json](worker-results.json) |
| 最终服务状态与隔离 | API healthy、Worker running，Gitea/Caddy/PostgreSQL/Office/DocumentServer healthy；无新增公开端口、无数据库网络，[deployment-manifest.json](deployment-manifest.json) |
| 验收对象清理 | 删除本次临时账号及3个专用仓库，旧临时Token请求返回401，凭据文件删除；[cleanup.json](cleanup.json) |

操作源码、镜像基础版本及SHA见 [operations-source.json](operations-source.json)。构建、备份、配置、接线和回退方式见 [部署说明](../../../../../services/upstream_sync/deploy/README.md)。实际部署用容器image ID固定为 `sha256:35eb1abce6114e669e7c806f3086cfb0ad650c464b41ca65e1de2f13b7bdc1fa`，通过Workbench上传前后校验image归档SHA-256。

## 变更与保留

新增独立 `sync-api`、`sync-worker` 两个受限容器和专用出站网络；没有公网端口、平台数据或Docker socket挂载，不接入PostgreSQL网络。原代理的现有只读socket挂载中只增加本服务的独立子目录，API不接触相邻聊天socket。代理只增加约定的两个精确API路径。原footer完整保留，在其后增加带CSP nonce的同步脚本；不把仓库内简版footer覆盖到现役主题。原服务的代码、路由、镜像和数据卷保持本次变更前内容。

私有配置/密钥、队列、普通账号操作Token不写Git。用户Token通过HTTPS与ASKPASS进入对应命令，终态清除队列密文；不声称内存/SQLite已安全零化。创建验收仓库的临时控制Token按原生接口要求另用write:user，真实同步仍只用read:user/write:repository，没有放宽生产Worker授权。测试账号及Token已撤销，截图均在凭据对话框移除后采集，没有真实用户密码或PAT。

本次没有向现有用户仓库推送或重置引用，也没有修改GitHub来源。验收只创建并清理专用普通账号的三个私有目标；只解析Git数据，不编译或执行任何导入代码。

## 备份、故障修正与未执行范围

变更前备份位于 `/opt/luojia/repository-services/backups/before-pr47-pr48-20261128T020238Z`，目录0700，含旧代理/footer/app.ini及381348字节PostgreSQL备份。当前没有schema变更；常规回退只恢复代理/footer并停新服务，不恢复旧数据库而丢弃部署后数据。实际生产回退、宿主机重启及全量LFS/Office业务回归均未运行；仅验证这些服务健康、相关旧路由和脚本保留。

部署预检修正了两项集成问题：Compose双引号把健康探针的CRLF转义成Python代码内换行（改用字节构造，并增加渲染后的编译回归）；docker cp不支持只读容器根（改在既有/tmp tmpfs内通过exec stdin写入候选配置，保留只读根）。另按安装版本帮助关闭了不需要的Gunicorn控制socket。它们均在路由切换前修复，旧站点未因这些预检错误切换到失败配置。

真实GitHub私库/组织SSO、GitLab/Codeberg现役私源、人工浏览器验收与生产安全门禁专项验收仍为NOT_RUN。公开源通过不能冒充这些项目通过；不更改原生分支保护或降低必需安全门禁。
