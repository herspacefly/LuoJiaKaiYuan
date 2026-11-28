# PR #47 / #48 的现役部署

2026-11-28 已将合并基线 `1d0c69e`（包含 PR #47 和 #48）部署到 `https://121.199.46.119:18443/`。本目录是本次实际使用的容器、预检和验收脚本；完整结果见 [现役证据](../../../docs/acceptance/evidence/upstream-sync/live-deployment-2026-11-28/README.md)。不直接覆盖主题或把基础 Compose 套回现役的 Office/LFS 配置。

## 实际组成与边界

- `Dockerfile` / `build.py`：固定官方 Python amd64 基础摘要，安装 Git 与锁定 Python 依赖；只复制明确列出的运行文件，不发送 `.local`、测试凭据、数据库或其他服务源码到构建上下文。
- `compose.yaml`：独立 API、Worker，非 root、只读根、cap-drop ALL、无 Docker socket、无公开端口、无平台数据/数据库挂载；只加入自己的出站网络。
- API 通过 `/run/luojia-chat/repository-sync/api.sock` 接入现有代理，只挂这个独立子目录，不挂相邻聊天 socket。API UID1000/GID991，匹配已核实的 Caddy supplementary group991；Worker UID1000/GID1000。目录0750、socket0770，配置和队列0700/0600。
- API 限256MiB/0.5CPU，Worker限1GiB/1CPU；单个 Worker 串行消费，临时 Git 工作盘512MiB tmpfs且 noexec，超限会失败，不表示仓库数量限制。更大仓库需维护者评估后调整资源。
- Git 命令使用受控 PATH；镜像确保 `/usr/bin/python3` 指向可用的 Python3.12，使 ASKPASS 在该 PATH 下可执行。CA bundle在私有/tmp中合并公共根与站点CA，不关闭TLS校验。关闭不需要的Gunicorn控制socket。
- PR #47 是可调用的核心模块，不自带新网页接口。本次已安装并用真实 GitHub 公开源实际调用 `import_repository()`。网页迁移继续走 Gitea 原生表单；PR #48 新增的同步按钮、接口、队列和 Worker 已接入现役。

## 已核实的服务器路径

| 对象 | 路径 |
| --- | --- |
| 现役平台 | `/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform` |
| 本服务 | `/opt/luojia/repository-services` |
| 部署脚本 / Compose | `/opt/luojia/repository-services/releases/pr47-pr48-1d0c69e` |
| 私有配置、密钥、站点CA | `/opt/luojia/repository-services/config` |
| 持久队列 | `/opt/luojia/repository-services/state` |
| 无秘密的 Compose 环境路径配置 | `/opt/luojia/repository-services/deployment.env`（0600） |
| 切换前配置与 PostgreSQL 备份 | `/opt/luojia/repository-services/backups/before-pr47-pr48-20261128T020238Z`（0700） |

配置中不存任何用户 PAT。用户首次点击同步按钮时提供平台 `read:user,write:repository` PAT；私源另需该来源的只读 PAT。公开源不用上游 PAT。只读 C03 OAuth 权限保持原样。

## 操作与复现

构建只在项目根目录、从已核实的提交执行：

```sh
python3 services/upstream_sync/deploy/build.py --tag luojia/repository-services:pr47-pr48-1d0c69e
python3 -m unittest discover -s services/upstream_sync/deploy -p 'test_*.py' -v
```

`prepare_server.py` 先备份旧 Caddy/footer/app.ini 与 Gitea PostgreSQL，准备专用目录与配置，拒绝替换已有服务配置；密钥随后在镜像内用 Fernet 生成，不输出密钥值。`enable_server.py` 比较备份时的 SHA，遇到并行修改立即停止；验证候选 Caddy 与 API socket 后只插入两个精确接口和新脚本，保留旧 footer，重启并等待健康；切换失败恢复旧配置。它们是本实例首次部署脚本，不应在已部署实例上重复运行以重建配置或密钥。

现役查看/重启本服务（不操作其他服务）：

```sh
docker compose --env-file /opt/luojia/repository-services/deployment.env \
  -f /opt/luojia/repository-services/releases/pr47-pr48-1d0c69e/compose.yaml ps
# 同一命令把 ps 换为 up -d --pull never，只更新本服务。
```

`seed_live_acceptance.py` 在隔离 Worker 内只为一次性 `deploy-sync-20261128-*` 普通账号建立专用测试仓库；不执行来源代码。创建仓库的控制令牌需要原生 API 要求的 `write:user,write:repository`，与真实同步所用的 `read:user,write:repository` 令牌分开，不传给同步 Worker任务。`browser_live.cjs` 的临时账号密码/Token只从 stdin进入；证书SPKI须先通过CA与名称校验取得。本次临时账号、3个仓库、令牌和凭据文件均已清理，不保存可复用登录。

## 回退

在维护窗口暂停新的同步提交，等待活动任务完成。恢复备份的 `.local/office.Caddyfile` 和 `gitea-custom/templates/custom/footer.tmpl`；Caddy配置须原位写入，避免现有单文件 bind mount 指向旧inode。重启本次实例的 Caddy/Gitea并验证健康，然后停止本服务，保留队列、配置、密钥及证据。不删除数据卷，不强制回退已同步的提交；数据库没有schema变更，常规回退不恢复数据库旧快照，以免丢弃部署后合法的新数据。

本次完成公开源的现役自动化验收；真实GitHub私库PAT/SSO没有专用来源，仍为NOT_RUN。没有执行主机重启或生产回退演练。512MiB工作盘、网络、保护分支或签名要求均可能使某次同步失败，页面会显示真实状态；不绕过这些限制。
