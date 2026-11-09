# B02 本机账号与 C/D 接入

接口包版本 `b02-local-handoff-v1`，2026-11-09。用于当前 Gitea28.3.0 受控实例；不是 C 的扩展服务契约，也不代表仓库 ACL、OAuth/Webhook 或完整 C02 已验收。原生登录/退出的本机实测见 session.json。

## 初始化与真实验证

在 B02 工作副本根目录执行，已有 `.local` 时复用，不能重复初始化平台秘密：

```bash
python3 infra/platform/manage.py check
python3 infra/platform/manage.py up
# 修改 Caddyfile 后显式应用配置；普通 up 不保证读取变更后的绑定文件。
python3 infra/platform/manage.py reload-proxy
python3 infra/platform/onboard.py --prepare-read-tokens --report docs/acceptance/evidence/T-B02/onboarding.json
```

`onboard.py` 调用 Gitea 正式 CLI 生成随机密码，捕获后直接写入被忽略的独立文件，不把密码放命令参数或输出。重复运行核对用户 ID、邮箱、活跃状态和管理员标记，复用现有凭据，不重复生成 Token。遇到同名外来账号、凭据文件链接/权限错误或创建响应丢失时拒绝继续，不自动覆盖或轮换。

| 账号 | 用途与权限 | 本机凭据文件 |
| --- | --- | --- |
| `b02-local-admin` | 仅本机运维管理员；不生成供 C/D 使用的管理员 Token | `.local/onboarding/b02-local-admin.json` |
| `b02-c-client` | 非管理员、受限测试账号；Token 仅 `read:user` | `.local/onboarding/b02-c-client.json` |
| `b02-d-reviewer` | 非管理员、受限测试账号；Token 仅 `read:user` | `.local/onboarding/b02-d-reviewer.json` |

表中路径相对 `infra/platform/`。这些是项目自建测试身份，不冒充成员个人账号，不授予组织/仓库角色。目录0700，文件0600。报告只含角色、路径、地址和公开 CA 指纹，不含密码或 Token。不要把整个 `.local` 或管理员凭据发给 C/D，更不能交给 Runner/扫描 worker。

初始化成功不等于可以恢复丢失的凭据。若 journal 的创建/Token 状态未完成，B AI 应先核对本任务 journal 和真实 Gitea CLI 结果，使用正式账号/Token 管理操作恢复；不手改 Gitea SQL，不重置未确认归属的账号，不通过删 journal 伪装首次运行。

## 可以接入什么

机器可读的本机清单为 [onboarding.json](../../docs/acceptance/evidence/T-B02/onboarding.json)：

- URL 固定 `https://localhost:8443/`；公开 CA 文件 `.local/ca.crt`，DER SHA256 在清单中。客户端按请求使用该 CA 验证证书和主机名，不用 `-k`，不自动安装系统信任。
- `GET/HEAD /api/v1/user` 允许读取当前身份。客户端只读取获准账号 JSON 的 `read_token`，以 `Authorization: token <injected-token>` 发出请求；不要打印请求头、Token 或完整凭据文件。
- 真实测试已验证匿名/错误 Token 为401，两个非管理员 Token 为200，响应身份 ID/登录名与初始化记录一致，`is_admin=false`。
- 身份路径的 POST、`?sudo=...` 变体、Token 管理路径及仓库写路径在代理处403。不据此声称 Token 撤销、仓库权限或写作用域已通过。
- C 未来集成服务使用内部 `postgres:5432/integration`，角色 `integration`，只注入 `.local/secrets/integration_db_password`；数据库没有宿主端口，不给 C Gitea DB 管理凭据，不给 D/worker 数据库凭据。
- OAuth client、Webhook HMAC 和可写 API 尚未配置；等 C 的正式回调/网络/权限需求明确后再由对应任务接续，不生成假配置。

每位成员可在自己的独立 clone 中运行同一份 Compose 和初始化脚本，生成各自秘密；相同测试登录名不表示不同实例共用身份。当前本机清单可直接支持受控身份读取开发，完整跨服务/跨机验收仍需实际网络和对应接口。

## 原生登录与退出

打开 `https://localhost:8443/user/login`，使用本人获准的测试账号文件中的 username/password；先按本机浏览器方式信任或核对开发 CA。不要把凭据贴到终端、截图或工单。当前只测试原生会话，不接 SMTP/公开注册/SSO。

登录 POST 必须携带精确 `Origin: https://localhost:8443`，跨站 Fetch Metadata 被拒绝。原生退出是 GET `/user/logout`，代理要求浏览器 `Sec-Fetch-Site: same-origin`，跨站或缺少来源标记时403；现代浏览器站内“退出”链接可用。没有 Fetch Metadata 的客户端需通过受审客户端显式发送正确来源；不为兼容而取消防护。Gitea 28.3.0 的登录路由允许任意来源，因此这里由代理补足来源限制；未修改上游账号系统。详见[原生路由](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/web/web.go)。

```bash
python3 infra/platform/verify_session.py --report docs/acceptance/evidence/T-B02/session.json
```

探针实测跨站登录/退出403、错误密码不建立原生会话、正确登录显示对应用户，以及退出后旧 Cookie 重放不再认证。API `/api/v1/user` 使用 Token；它的401不能当作网页 Cookie 无效的证据。请求中的密码/会话 Cookie 不进入报告。正式管理员 UI 和其他未知路径仍403，不能把运维账号存在当作管理 UI 已开放。

## 跨机访问的准备边界

`localhost` 仅指当前客户端机器。本轮没有开放 Windows 防火墙、监听公网、安装主机 SSH 服务或验证另一台电脑。需要共享实例时，B 提供经批准的主机/网络和最小访问身份；可使用已有获准的 SSH 端口转发，仅映射代理8443，例如：

```bash
ssh -N -L 127.0.0.1:8443:127.0.0.1:8443 <approved-tunnel-user>@<approved-test-host>
```

这条模板依赖尚未提供的真实主机及访问身份，并未执行。它是主机访问隧道，不是 Gitea Git SSH；不要求向 C/D、CI 或 worker 提供主机管理员密钥。客户端端口需事先确认可用，不终止不明进程。CA 公开证书与指纹经批准渠道核对；平台 CA 私钥永不外发。跨机可达性必须由真实第二端验证，不能用本机隧道说明冒充成功。

## SSH 的本机验证

```bash
python3 infra/platform/verify_ssh.py --report docs/acceptance/evidence/T-B02/ssh.json
```

该脚本使用相同固定镜像创建独立临时 Gitea/PG、随机回环 SSH 端口、独立卷/凭据和测试用户。服务端公钥从自己的容器取得后固定到专用 known_hosts；验证正确用户/密钥成功且无 shell、错误密钥被拒、错误服务端公钥被拒。测试不创建仓库、不 clone/push、不执行仓库代码。成功后删除且仅删除该次临时项目的容器、网络和卷；清理失败非零并给出残留位置。

正式平台 SSH 仍关闭。B02 的 SSH 传输/身份准备已有真实证据，仓库 clone/push 和权限演示属于 B03，接收/最终 ref 的完整安全链属于 C07/B08 等任务。不能要求这些后续任务全部完成才能承认本轮传输验证，也不能据此提前开放正式写入口。
