# 一次提交创建与迁移仓库

本功能复用 Gitea 28.3.0 的创建表单、鉴权、CSRF、迁移队列与任务结果，不修改上游核心，也不另建账号系统。用户无需执行 Git、修改配置或联系管理员逐次增加配额。

## 用户操作

- 新建：进入右上角“＋ → 新建仓库”，填写名称，点击“一键创建仓库”。默认初始化 README；所有者和可见性始终可见，其他选项可展开调整。
- 迁移：进入“＋ → 迁移仓库”，选择来源、粘贴 HTTP(S) clone 地址，名称自动填写，点击“一键迁移仓库”。自动拉取代码、分支和标签；原生任务页显示进度、失败与完成状态。不默认开启持续镜像。
- 私有来源需要有读取权限的凭据，可在高级选项填写；GitHub 私库应生成只授权该仓库、短期有效的 fine-grained PAT，迁移代码至少授予 Contents: Read-only（Metadata 为默认读取），粘贴到 Access Token，并勾选目标仓库的私有可见性。仅迁移代码时不勾选 Issues/PR 等额外项目，一次性迁移成功后撤销令牌，不把令牌发到聊天或写入 URL。用户名和凭据不得嵌入 URL。GitHub Issues/PR 等元数据是否迁移仍由所选来源适配器、选项和权限决定，不保证仅凭 Git URL 完整复制所有 GitHub 数据。

系统自动验证仓库名、重名、当前用户/所有者权限、来源及迁移错误，Git 拉取启用对象完整性检查。用户手工修改的仓库名不会因更改 URL 被覆盖；浏览器前端防止重复点击，后端依靠原生同所有者同名唯一性防止重复创建。禁止 JavaScript 时保留原生表单，用户仍可手动填写并提交。

## 迁移故障定位

出现 `lookup api.github.com on 127.0.0.11:53: server misbehaving` 时，先检查 Gitea 容器的实际网络、默认路由与容器内域名解析；127.0.0.11 是 Docker 内置 DNS，报错不等于应直接替换公共 DNS。若宿主机解析成功而容器仅连接内部网络，应恢复项目已有的非内部 `ingress` 网络，并让基础 Compose 持久保存配置，随后检查容器内 HTTPS GitHub API 与实际迁移。不要关闭 TLS 或开放数据库端口。

网络正常后，私有来源无凭据通常仍返回 404/鉴权失败。重新打开迁移表单填写新令牌；旧任务重试不会自动获得新凭据。失败任务可能占用目标名称，可用新名称迁移；不自动删除用户仓库或失败任务。

## 配额及安全边界

`MAX_CREATION_LIMIT / USER_MAX_CREATION_LIMIT / ORG_MAX_CREATION_LIMIT = -1` 取消默认仓库数量上限；单账号已有的显式上限需统一迁移为 `-1`（继承不限量的全局默认），不是简单把全局 `0` 改成一个更大的正数。不取消磁盘容量、请求大小、迁移超时及资源限制。

Gitea 增加到项目自有非内部 `ingress` 网络，以访问公网来源；不发布 Gitea/数据库端口，PostgreSQL 仍仅接内部 `data` 网络。`[migrations] EGRESS_MODE=lax` 使用 Gitea 对公网来源的原生地址策略，空 allow list 不豁免私网/回环/链路本地地址，连接及重定向时重新检查；不禁用 TLS 校验，不允许本地路径导入。其他组件的全局出站策略保持原值。

Git `fetch.fsckObjects / transfer.fsckObjects / receive.fsckObjects=true` 校验 Git 数据完整性。**这不等于 secret/SAST/SCA 安全扫描，也不提供可信合并授权。** 当前 B08/D08 仅支持固定样例，不能直接为任意导入仓库出具放行证据。正式开放仍须按项目安全基线补齐导入暂存、确定性扫描、首写保护及可信发布接线；本 PR 是功能准备，不授权跳过这些门禁，不宣称任意不可信仓库已获安全验收。不运行导入仓库的安装脚本、测试、工作流或其他代码。

原生同步迁移 API 对不存在的来源返回失败，但可能保留空仓库占位。占位不是成功导入；原生网页迁移任务的失败状态按其任务记录展示。不要自动删除或覆盖用户已有同名仓库。2026-11-24 作者复测已补齐隔离 PostgreSQL 与真实 Chromium 的原生登录、创建、迁移队列、错误提示及跨站拒绝检查；见[作者自测](../../docs/acceptance/evidence/repository-onboarding/author-selftest-2026-11-24/README.md)。现役 HTTPS/定制主题已在后续[部署验收](../../docs/acceptance/evidence/repository-onboarding/live-deployment-2026-11-24/README.md)通过；2026-11-26 已补充 GitHub 与 GitLab 原生适配器、普通 Git 方式的现役迁移 API 验证，GitHub 网页单次提交及 GitLab 网页 HTTP/1.1 传输验收也已完成，见[现役外部迁移复验](../../docs/acceptance/evidence/repository-onboarding/live-migration-2026-11-26/README.md)。真实私有 GitHub 来源仍未验收。

## 既有实例升级（维护者一次操作）

普通用户不需要执行以下步骤。2026-11-24 用户已授权 AI 接续部署，ECS 现役实例 `luojia-b02-a8a11e8d` 已完成创建/迁移的 HTTPS 浏览器和 API 验收，端口 `18443`；[部署记录](../../docs/acceptance/evidence/repository-onboarding/live-deployment-2026-11-24/README.md)含实际配置、结果、备份与回退位置。现役配置位于 `/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/.local/app.ini`，维护前仍须核对挂载和实例归属。

1. 核对部署授权及安全接线前置，备份当前 Compose/override、私有 app.ini、现有 custom 目录；保留用户数据卷，不运行 `init` 重建凭据。
2. 在独立私有输出目录准备配置，不修改源文件或重启服务：

   ```bash
   python3 infra/platform/repository_onboarding.py prepare \
     --config infra/platform/.local/app.ini \
     --output infra/platform/.local/repository-upgrade
   ```

   输出目录 0700，`app.ini` 与 `app.ini.before` 均 0600，内容含私有配置，不能提交或复制到聊天。工具保留不相关设置和凭据，只更新本功能的配额、迁移和 Git 完整性选项。以配置属主身份运行；若由 root 管理 UID1000 配置，应先建立 root 所有、0600 的私有快照，再对该快照运行准备工具，不放宽原文件权限。
3. 将准备配置部署到已核实挂载源，保留 uid/gid/mode；使用当前实例实际的 Compose/override 重建 Gitea，使配置、两项只读 custom 文件挂载和 `ingress` 网络同时生效。Compose 已声明这两项文件挂载；已有定制主题无需整目录覆盖。若实例已存在 `templates/custom/footer.tmpl`，先合并原 footer 中的功能与本次脚本引用，避免遮盖已有定制。不得向代理添加直接访问后端的旁路。当前实例保留已有 custom 整目录只读挂载。2026-11-25 排查发现单独使用基础 Compose 重建会丢失原 override 提供的出站网络，现已将 `ingress` 持久化到现役基础 Compose 的 Gitea 网络列表；原 override 仍兼容，但不再是保持出站的必要条件。重建时还需保留 `public/assets/luojia-repositories.js` 和 `templates/custom/footer.tmpl`，避免只覆盖主题后丢失页面增强。实例另设置 `default_sni 121.199.46.119` 修正 IP 访问证书名称，沿用内部 CA。
4. 一次性归一现有账号覆盖项：管理员在私有 0600 文件中提供专用短期 API Token，通过站点自身的已验证 HTTPS origin 调用官方 API。Token 需具备所用版本要求的用户/管理员管理权限，不交给浏览器或扫描 worker。先看计划，再执行：

   ```bash
   python3 infra/platform/repository_onboarding.py normalize-users \
     --origin https://platform.example \
     --token-file /private/path/admin-token --ca-file /private/path/ca.crt
   # 同一命令添加 --apply 才执行账户更新。
   ```

   工具先完整分页，随后逐账号调用 `PATCH /api/v1/admin/users/{username}`，仅将 `max_repo_creation` 设为 `-1`，并原样携带 `source_id/login_name`，避免破坏外部登录关联。不改账号密码、管理员身份或访问权限。Gitea User API 不返回数量上限字段，因此报告只记 API 确认，不伪造该字段回读；应以普通账号实际新建验证。中断时保留已成功更新，修复故障后可幂等重跑，不声称事务回滚。结束后撤销专用 Token。新账号默认继承不限量配置；后续管理员再次设置显式账号限额会覆盖该默认。
5. 验证普通账号新建、公共来源迁移及其 refs/对象、私有来源授权、重名/越权/无效来源/SSRF 反例、原生任务失败展示和安全门禁，再由获准维护者开放。未覆盖或失败的检查不得记成功。

回退时关闭本次入口，恢复备份的 app.ini、Compose/override 和 footer 后重建 Gitea，不删数据卷或新增用户仓库。账号归一操作不修改仓库或权限；若需要恢复旧的逐账号配额，须使用变更前另行保留的运维记录，API 本身不暴露该字段用于备份。当前工具不会自行停止服务、部署或回退。

## 验证与实际结果

```bash
python3 -m unittest discover -s infra/platform -p 'test_*.py'
node --check infra/platform/gitea-custom/public/assets/luojia-repositories.js
# 页面逻辑测试依赖仅用于开发，不进入平台镜像：
npm install --prefix infra/platform/.local/repository-ui-test --no-audit --no-fund jsdom@26.1.0
NODE_PATH=infra/platform/.local/repository-ui-test/node_modules \
  node --test infra/platform/test_repository_ui.cjs
python3 infra/platform/verify_repository_onboarding.py --report /tmp/new-onboarding-report.json
# 可选 PostgreSQL + 真实 Chromium；开发依赖准备见下方作者自测说明：
# python3 infra/platform/verify_repository_onboarding.py --database postgres --browser --migration-service github --report /tmp/new-browser-report.json
git diff --check
```

最后的真实探针使用锁定官方 Gitea 镜像、一次性 SQLite、随机容器名、回环端口、临时账号和公网 `octocat/Hello-World`，只解析 Git 数据，不运行其代码；结束后精确删除本次容器和工作区。通过源/目标分支和标签 OID 对照以及 `git fsck --full --strict` 验证迁移结果；七次连续创建检验旧零配额及固定小配额回归，不用有限次创建声称数学证明“无限”。报告保留真实范围与清理结果。

原始结果及首次探针的两项验证修正见 [证据](../../docs/acceptance/evidence/repository-onboarding/README.md)。跨成员配套：B 审配置/网络/维护步骤，C 审原生 API/页面行为，D 审导入安全接线及覆盖；本轮没有新增运行依赖、接口服务或业务数据库迁移。

官方依据：[数量与迁移配置](https://docs.gitea.com/administration/config-cheat-sheet/)、[原生 custom footer 扩展](https://docs.gitea.com/administration/customizing-gitea/)、[28.3 账号修改契约](https://github.com/go-gitea/gitea/blob/v28.3.0/modules/structs/admin_user.go)、[迁移来源配置](https://github.com/go-gitea/gitea/blob/v28.3.0/modules/setting/migrations.go)。
