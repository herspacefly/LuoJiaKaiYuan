# PR #43 现役部署与验收

2026-11-24，Asia/Shanghai。用户明确授权 AI 接续其第 8 步，完成服务器部署和现役验收。PR #43 已由用户合并，部署来源为 `a81a0e97dc25df826b1ad9e60d82080a70499e9c`；本轮不代签独立评审，不重复合并 PR。

网站：`https://121.199.46.119:18443/`。项目 `luojia-b02-a8a11e8d`，Gitea/Caddy/PostgreSQL 三个服务最终均健康。用户原先停止的 Gitea 已恢复，三项仓库数量上限均为 `-1`，创建与迁移页面脚本已生效。本次只对创建/迁移功能验收，不是整个平台安全或灾备认证。

## 现场起点与变更

接手时 Gitea 已停止，Caddy 因后端停止而不健康；源码归档及数据库/数据/配置备份已经准备，新配置及页面文件尚未应用。核对四个部署必需源码文件与合并提交 SHA-256，数据库备份经 `pg_restore --list` 检查可读，备份配置与接手时配置一致。

本轮使用既有主题整目录的只读挂载，将脚本部署到 `gitea-custom/public/assets/luojia-repositories.js`，合并 `templates/custom/footer.tmpl`，通过 `pr43-onboarding.override.json` 给 Gitea 增加 `ingress` 出站网络。原有 33 个主题文件逐文件摘要一致，数据库和 Gitea 后端均未发布端口，镜像及持久卷保留。

通过官方管理 API 归一 4 个当时存在的账号限额，其中 2 个为本轮临时验收账号；原有 2 个账号的登录关联、管理员/受限/激活等身份字段前后核对一致。临时账号最终删除，原有 2 个账号保留。User API 不返回配额字段，因此不伪造逐账号配额回读；通过 API 确认、全局配置和普通账号实际连续建库验收。

公网 TLS 检查发现原来的无 SNI IP 访问返回 localhost 证书。实例 `Caddyfile` 增加 `default_sni 121.199.46.119`，经 `caddy validate` 后重建 Caddy；原内部 CA 保留。之后公网 IP 与 localhost 的证书链和名称检查均通过。浏览器只信任从已通过 CA/名称验证的 TLS 连接取得的精确叶证书公钥，不使用全局忽略证书错误；这不表示个人浏览器或操作系统已信任该内部 CA。

## 实际证据

| 范围 | 结果 | 证据 |
| --- | --- | --- |
| 源码、备份、配置、主题脚本、网络与 Gitea 重建 | PASS | [部署](apply-report.json) |
| HTTPS 健康、脚本、账号限额与身份字段 | PASS | [账号与服务检查](bootstrap-report.json) |
| IP/localhost TLS 名称及链 | PASS | [实例修正](tls-report.json)、[外部连接](external-https.json) |
| 公网 HTTPS 原生页面与真实 Chromium | 10 项 PASS | [浏览器](browser-final.json) |
| 普通账号 API、迁移 refs、Git 完整性、原主题保留 | 16 项 PASS | [API/Git](api-report.json) |
| 本次临时资源清理 | 10 个临时仓库、2 个临时账号移除，令牌撤销，临时凭据文件移除 | [清理](cleanup-report.json) |
| 清理后的三个服务、配额、HTTPS 和脚本 | PASS | [最终状态](final-report.json) |

浏览器实际验证：原生登录、一键创建 README、重名错误、跨站提交拒绝、迁移名称自动填写和手工修改保留、一次提交完成原生迁移、禁止来源可见错误、无 JavaScript 异常及匿名创建转登录。API/Git 另实际连续创建 6 个私有临时库，核对匿名私库拒绝、普通账号管理写入拒绝、README 回读、`git fsck --full --strict`，以及目标全部 3 个分支引用与公共 GitHub 源一致。测试没有运行导入仓库的脚本、构建、工作流或模型。

## 遇到的问题及处理

- 准备工具拒绝 root 直接读取 UID1000 所有的 0600 配置；[首次记录](apply-history-20261124T122639387411.json)保留，发生时未修改现役配置。维护控制面核验固定文件的属主、权限及快照一致性后使用同一纯渲染器；随后另对 root 所有的受保护快照调用原工具，确认输出与现役配置逐字节相同。未放宽配置权限。
- [浏览器首次尝试](browser-attempt-1.json)的 APIRequestContext 不共享 Chromium 的内部 CA 信任，因此跨站检查没有发出应用请求。改为真实浏览器的跨站表单。
- [第二次尝试](browser-attempt-2.json)将攻击表单放在同一浏览器会话，影响后续登录态。改为独立的攻击上下文，最终 10 项通过；未削弱跨站请求的 403 断言。
- [API 初次尝试](api-attempt-1.json)使用的临时令牌缺少 `/user/repos` 所需的 `write:user`，返回 403。仅为本轮临时普通账号换发必要的 `write:user,write:repository` 令牌，旧令牌立即撤销，[修正记录](test-token-scope-report.json)保留。原有账号的访问权限未调整。

这些失败没有改记为 PASS。最终验收与清理报告独立保存，临时测试对象通过创建回执的账号 ID、仓库 ID、名称和所有者核验后删除，没有使用用户清除选项或删除数据卷。

## 维护位置与回退

部署目录：`/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform`。用户备份：`/opt/luojia/pr43-backup-20261124-201630`。本轮私有维护记录在其 `ai-continuation/`；包含敏感配置的快照仅留服务器私有目录，不进入 Git。`.local/pr43-backup-path` 保存备份路径。

2026-11-25 后续故障修复已将 Gitea 的 `ingress` 网络写入现役基础 Compose，原 override 可继续使用，但不再依赖它维持出站。此次同时恢复了被后续主题部署移除的两个页面文件，见[故障修复记录](../github-migration-fix-2026-11-25/README.md)。以下命令保留原兼容入口：

```bash
docker compose \
  --project-name luojia-b02-a8a11e8d \
  --env-file /opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/.local/platform.env \
  -f /opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/compose.yaml \
  -f /opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/pr43-onboarding.override.json \
  ps
```

实际重建使用同一命令前缀加 `up -d --no-deps --force-recreate --pull never --wait --wait-timeout 180 gitea`，Caddy 修改另经 `caddy validate` 后单独重建。不要从通用模板覆盖现役定制主题、私有 app.ini 或实例的 TLS 默认名称。

如需配置回退，停止 Gitea，使用 `ai-continuation/app.ini.before`、`Caddyfile.before` 和用户原主题备份恢复本轮改动，移除本轮新增脚本/footer，再用原单份 Compose 重建 Gitea/Caddy。保留所有数据卷及部署后新仓库。没有执行整库恢复或现场故障回退演练，不将“备份存在”称为恢复演练通过；账号归一操作也不由配置回退逐账号逆转。

真实私有 GitHub 来源未运行；任意仓库的 secret/SAST/SCA、首写保护和可信发布仍未接线，不计作本次 PASS。当前完成的是已授权的仓库创建/迁移部署及对应现役验收。
