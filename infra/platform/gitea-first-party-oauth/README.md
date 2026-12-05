# 珞珈开源站内登录接续

Gitea 28.3.0 会在首次授权时展示同意页。站内集成可启用本补丁，由 Gitea 为符合条件的普通用户创建获奖看板、AI 工作台、发布审核和 Office 文件编辑的一方授权。Gitea 仍签发原生授权码，各模块仍用自己的 OAuth 密钥和 PKCE verifier 交换令牌并检查原有权限。管理员和受限账号、其他 OAuth 客户端、非顶层站内导航以及新增或变更的权限仍经过原生授权流程。Office 是唯一允许在同源仓库页 iframe 中接续的一方客户端，且只接受固定回调和准确范围；其他 iframe 仍进入原生确认流程。站点管理员功能使用独立客户端。 [Gitea 28.3.0 授权实现](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/web/auth/oauth2_provider.go)

## 构建和验证

使用 Linux amd64 和 Go 1.27.3，准备通过校验的上游源码归档和官方 Linux amd64 可执行文件。构建复用该官方文件中的前端资源，新增代码范围为服务端 OAuth。构建脚本核对两个输入的固定 SHA-256、应用补丁、编译并执行隔离 SQLite OAuth 路由测试，通过后才输出可部署二进制和它的 SHA-256。 [源码归档](https://codeload.github.com/go-gitea/gitea/tar.gz/refs/tags/v28.3.0) [官方 Linux amd64 二进制](https://dl.gitea.com/gitea/28.3.0/gitea-28.3.0-linux-amd64)

```sh
sh infra/platform/gitea-first-party-oauth/build.sh \
  /path/gitea-28.3.0.tar.gz /path/gitea-28.3.0-linux-amd64 /path/gitea-28.3.0-luojia-sso
```

测试覆盖普通用户四项首次授权、授权码和 PKCE 交换、账号绑定，以及 Office 同源 iframe 接续；匿名用户、管理员、跨站请求、非 Office iframe、额外或变更权限、非 S256 和第三方客户端仍回退到原生流程。

## 启用和回滚

1. 核对 Gitea 实际版本为 28.3.0，保留现有容器配置和 `app.ini` 备份。将通过检查的二进制部署到受控目录并核对 SHA-256。附加本目录的 Compose override，并把环境变量 `LUOJIA_GITEA_FIRST_PARTY_BINARY` 设置为该文件的绝对路径。Compose 保留原有锁定的 rootless 镜像和 `/usr/local/bin/gitea` 启动脚本，只读挂载到实际可执行文件 `/app/gitea/gitea`。
2. 在实际挂载的 `app.ini` 的 `[oauth2]` 节内配置各服务现有的客户端 ID，不要写入客户端密钥。需使用独立的 confidential 客户端，每项客户端只有一个下表中的站点同源 HTTPS 回调。可只启用需要的服务，留空项继续展示 Gitea 同意页。

| `[oauth2]` 配置键 | 固定回调 | 所需范围 |
| --- | --- | --- |
| `LUOJIA_CHAT_CLIENT_ID` | `/chat/oauth/callback` | `write:user write:repository write:organization write:notification` |
| `LUOJIA_AWARDS_CLIENT_ID` | `/awards/auth/callback` | `read:user read:repository` |
| `LUOJIA_REVIEW_CLIENT_ID` | `/review/oauth/callback` | `read:user read:repository write:repository` |
| `LUOJIA_OFFICE_CLIENT_ID` | `/platform/api/v1/office/auth/callback` | `read:user write:repository` |

3. 查看 Compose 实际配置后重建 Gitea 容器。API 保持报告上游兼容版本 `28.3.0`。用容器内的 `gitea --version` 确认构建标记 `luojia_first_party_oauth`，并核对挂载文件的 SHA-256、主站健康端点和原生登录。用无现有授权的隔离普通账号进入已启用模块，同时用隔离账号检查第三方或管理员首次授权。Gitea 审计事件会记录一方授权和范围。
4. 回滚时移除四个配置键和只读二进制挂载并重建 Gitea，再核对原版构建标记和健康。补丁沿用原生授权表，已签发的授权遵循现有 Gitea 到期与撤销规则。若需撤销已签发的一方授权并保持断开，先停用对应客户端的配置键，再在 Gitea 应用授权管理中撤销。
