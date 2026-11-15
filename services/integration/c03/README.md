# C03 单服务器会话与权限边界

实现范围：Gitea confidential OAuth2 授权码、Authlib S256 PKCE、300秒 state 的数据库原子消费、服务端随机会话标识、30分钟绝对授权上限、加密访问令牌、CSRF/退出、当前用户及仓库权限复核。不含 C04 任务/报告、C08 最终 ref 或生产验收。

## 安装与启动

要求 Linux amd64/Python3.12、独立 PostgreSQL 集成库角色（B02 的 integration 库/角色）、已注册的 confidential OAuth 应用。仅请求 `read:user read:repository`；不采用默认 OIDC scope，避免 Gitea 默认完整权限。注册精确回调 `C03_PUBLIC_ORIGIN/platform/api/v1/auth/callback`。身份与实例配置由操作者设置，不从客户端输入或 forwarded 头生成。

```sh
python3 -m venv services/integration/.local/c03-venv
services/integration/.local/c03-venv/bin/pip install --require-hashes -r services/integration/c03/requirements.lock
export PYTHONPATH=services/integration/c03:services/integration
# 按 config.env.example 从受控服务配置注入 C03_*，不要把真实值放命令行或仓库。
services/integration/.local/c03-venv/bin/flask --app c03:create_app init-db
services/integration/.local/c03-venv/bin/gunicorn --bind 127.0.0.1:8093 --workers 2 --certfile /etc/luojia-c03/tls.crt --keyfile /etc/luojia-c03/tls.key --access-logfile /dev/null 'c03:create_app()'
```

B 配置专属 TLS origin 转发至 loopback8093，保留真实 Host；服务自行校验 Host/HTTPS，不启用 ProxyFix。反向代理终止 TLS 时，应使用 TLS 连接服务或经评审改为独立可信代理适配，不能直接禁用 HTTPS 检查；此时 gunicorn 应配置服务证书 `--certfile`/`--keyfile`，代理校验证书。关闭 OAuth 回调 query 的访问日志（含代理），限制请求8192字节、超时与连接速率；不开放跨域 CORS。不与任务容器共享 session目录、集成库或密钥，不开放未知作业。

会话使用 Flask-Session CacheLib 文件后端（单服务器共享私有目录），目录必须服务用户所有0700，文件0600，阈值1000；容量淘汰会话时重新登录，不降级为客户端会话。独立 PostgreSQL 存 state 和 Fernet 密文访问令牌，无 refresh_token、账号密码或 Gitea 内部表访问。SQLite 仅用于 TESTING；服务模式要求 postgresql+psycopg URI。依赖闭包在 Linux amd64/CPython3.12 解析，锁入各精确版本的官方 PyPI wheel 哈希以兼容服务器不同 glibc，不允许源码包临时构建。其他 Python 版本须重新解析并评审。

## 数据迁移、清理与恢复

`init-db` 幂等创建 v1 的 `c03_grants/c03_oauth_attempts/c03_schema_revision`，仅允许在独立集成库执行。服务角色只拥有自己的库/表，无 superuser/createdb/createrole，不能连接 Gitea 数据库。后续结构变更需新迁移，不覆盖既有表。每分钟由专属服务调度执行 `flask --app c03:create_app purge-expired`，删除到期 state/令牌；CacheLib 按过期和阈值回收文件。

恢复时停止 C03、先备份独立库/配置和受控密钥，再恢复同版本 schema。恢复后清空 `c03_grants/c03_oauth_attempts` 和本服务专属 session目录，换 SECRET_KEY/Token加密钥，要求全部重新 OAuth 登录；不要恢复旧授权。只清自己的授权材料，不触碰 Gitea 表、平台卷或用户仓库。回滚 v1 前停止服务并备份该独立库；尚无数据升级迁移，不能用 downgrade 删除真实业务数据。

## 接口与失败语义

见 [接口契约](../../../docs/contracts/c03-session.md)。`require_repository(repository_id, write=False)` 供后续 C04 在每次任务/历史报告访问时调用；不缓存跨请求 ACL，不把演示样例许可当其他用户授权。现有服务只提供会话和访问判定，不建立假任务/报告入口。

每次受保护请求都用当前会话的原 OAuth token 调用 `/user` 校验固定主体，再调用 `/repositories/{id}` 取得当前权限。无登录/原 token 撤销401；无权、跨库、不存在或缺权限404；Gitea/权限依赖不可用503；state错误400；CSRF403；存储故障503。退出在 Gitea 故障期间仍可凭本地会话与CSRF执行，原子删除授权行并清浏览器 session，重放旧 Cookie 不能复活授权；退出只撤销本服务会话，用户可在 Gitea 撤销整个应用授权。

## 检查与真实实验

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/c03:services/integration services/integration/.local/c03-venv/bin/python -m unittest discover -s services/integration/c03/tests -v
# 操作者在具备 Docker 的隔离测试主机执行；新建独立临时资源，不接受真实实例URL或凭据。
PYTHONPATH=services/integration/c03:services/integration services/integration/.local/c03-venv/bin/python services/integration/c03/verify_real.py --allow-disposable-write --report /tmp/c03-real.json
```

本地测试中的 HTTPS 身份提供方是明确替身，真实 Authlib/PKCE/数据库/会话组件仍实际执行。真实实验另运行 B02 锁定 Gitea/PostgreSQL/Caddy，只通过原生 OAuth登录/同意和正式 API 访问，无害固定仓库，无构建/扫描/模型。临时 profile 复用已审 C02 初始化，资源名因此保留 luojia-c02 随机前缀；C03 专属改动只开启临时实例 OAuth/login，操作者通过该实例专属 internal bridge 访问集成库，不发布数据库端口。原平台保持不变。

依据：[Gitea OAuth2](https://docs.gitea.com/development/oauth2-provider/)、[Flask-Session 安全配置](https://flask-session.readthedocs.io/en/latest/security.html)。版本实际行为以真实报告为准，不从文档推导验收通过。

部署模板位于 deploy/luojia-c03.service 与 purge.service/timer。B 将其按实际安装路径审查后部署；专属 luojia-c03 用户、0700数据目录、0600环境文件/私钥须先创建。模板不自动安装、不修改平台代理或现有服务。
