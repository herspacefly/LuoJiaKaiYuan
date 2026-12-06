# LFS 上传 OAuth 密钥故障修复记录（2026-12-06）

## 现象与范围

2026-12-06 17:43–17:44（Asia/Shanghai），用户在 `https://121.199.46.119:18443` 的仓库上传页点击“使用 LFS 上传 Office 文档”后看到错误页。Office 薄服务日志同时出现 4 次：

```text
[2026-12-06 09:43:46,890] WARNING in app: Office OAuth rejected: type=OAuthError
[2026-12-06 09:43:50,789] WARNING in app: Office OAuth rejected: type=OAuthError
[2026-12-06 09:43:57,547] WARNING in app: Office OAuth rejected: type=OAuthError
[2026-12-06 09:44:27,580] WARNING in app: Office OAuth rejected: type=OAuthError
```

对应时间均为 UTC，即本地 17:43–17:44。故障发生在 Gitea OAuth 授权码换取访问令牌的阶段，尚未进入仓库权限检查和文件写入；同一问题也会让文件页的 Office 在线查看/编辑无法建立服务端会话。

## 根因

Gitea `oauth2_application.client_secret` 列只保存 bcrypt 哈希。`models/auth/oauth2.go` 的 `GenerateClientSecret` 生成明文 `gto_…` 后写入 `bcrypt` 哈希，`ValidateClientSecret` 用 `bcrypt.CompareHashAndPassword` 校验。

线上 `luojia-office` 应用（`id=11`，`client_id=b559afb4-c1c5-4bf5-86b5-d7b7fb86e7cd`）的该列被直接写入了 56 字节明文 `gto_…`，而其余 3 个可用的服务应用均为 60 字节 `$2a$10$` 哈希：

| 应用 | id | `client_secret` 前缀 | 长度 | 结果 |
| --- | ---: | --- | ---: | --- |
| 珞珈开源 AI 聊天工作台 | 6 | `$2a$` | 60 | 正常 |
| luojia-review | 8 | `$2a$` | 60 | 正常 |
| Luojia Chat Site Administration | 10 | `$2a$` | 60 | 正常 |
| luojia-office | 11 | `gto_` | 56 | 失效 |

因此任何客户端提交正确明文密钥时，Gitea 都会把明文当作哈希去比较并失败，令牌端点固定返回：

```json
{"error":"unauthorized_client","error_description":"invalid client secret"}
```

该行 `created_unix` 和 `updated_unix` 同为 2026-12-05 12:33:00 UTC，说明应用记录是在 2026-12-05 一次性写入的，不是此后被篡改。Office 使用的密钥文件（`.local/secrets/office_client_secret`，0600）自 2026-11-27 起未变化，内容与错误写入数据库的明文一致；本次没有轮换密钥，只修正了存储形式。

## 修复操作

1. 备份目录 `/opt/luojia/office-oauth-fix-20261206/`（0700），先备份改动前的 `oauth2_application` 行。
2. 使用服务器上 Gitea 28.3.0 构建目录已缓存的 `golang.org/x/crypto v0.58.0`，离线编译一次性 bcrypt 工具，读取现有密钥文件生成 `$2a$10$` 哈希，并做哈希-明文自校验。
3. 仅更新一条记录：

```sql
UPDATE oauth2_application
   SET client_secret = :'hash',
       updated_unix = EXTRACT(EPOCH FROM now())::bigint
 WHERE id = 11
   AND client_id = 'b559afb4-c1c5-4bf5-86b5-d7b7fb86e7cd';
```

没有修改 `app.ini`、Office 环境变量、密钥文件或镜像，没有重启 Gitea/Office。新值为 60 字节 `$2a$10$`，与正常应用一致。

## 验证

### 令牌端点探针

使用现有客户端凭据和无效授权码请求 `/login/oauth/access_token`：

| 阶段 | 响应 |
| --- | --- |
| 修复前 | `400 unauthorized_client: invalid client secret` |
| 修复后 | `400 unauthorized_client: client is not authorized` |

修复后的错误来自“找不到该授权码”，说明客户端密钥校验已通过。探针只输出错误码，不输出密钥。

### 真实网页往返

使用临时账号和临时私有仓库，按用户实际路径执行（结束后删除仓库和账号）：

| 步骤 | 结果 |
| --- | --- |
| 临时账号网页登录 | `303` 回首页 |
| `GET /platform/lfs/upload?owner=…&repo=…&branch=main&directory=`（带浏览器 Fetch Metadata） | `200`，返回“上传文档大文件”表单 |
| 表单 `POST` 一个 `.docx` 文件 | `303` 回到 `…/src/branch/main/sample.docx` |
| Gitea Contents API 回读该文件 | 内容为 `version https://git-lfs.github.com/spec/v1` 单层 LFS 指针，声明大小 48 字节 |
| `.gitattributes` | `200`，已由上传流程维护 |
| 清理 | 仓库删除 `204`；临时账号及仓库均无残留 |

同一轮验证中没有再出现 `Office OAuth rejected`。`/api/healthz`、`/platform/api/v1/office/health` 和 `/platform/api/v1/office/readiness` 均为 200。

## 回退

改动只影响 Gitea 数据库中的一个存量值，且新值已被真实往返验证；密钥本身没有变化。若该值再次被写坏，可运行 `/opt/luojia/office-oauth-fix-20261206/repair.sh`，从密钥文件重新生成 bcrypt 哈希并更新同一行，脚本可重复执行。若需轮换密钥，应在 Gitea 中重新生成应用密钥，再同步 Office 密钥文件和 `client_id` 配置。

备份目录保留编译好的哈希工具、本次生成的哈希和 `repair.sh`；包含明文密钥的临时行转储在验证完成后删除，避免在密钥文件之外保留第二份明文。

## 边界与后续

- 本次由 AI 用临时账号完成真实网页往返；用户本人浏览器尚未再次点击确认。首次点击若出现 Gitea 授权确认页，属于一方 OAuth 对管理员/不符合自动接续条件的正常回退，确认后即可进入上传页。
- 2026-12-06 09:53:53 UTC 另有一条 `Authorization failed: Client ID not registered` 警告，出现在修复前，未在本次真实往返中复现，也不是本次 `invalid client secret` 的原因；未据此改动配置。
- 该故障的部署教训已写入[Office 接口契约](../../../../contracts/office-integration.md)：`oauth2_application.client_secret` 必须保存 bcrypt 哈希，不能写入明文。
