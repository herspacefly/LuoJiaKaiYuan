# T-D02 核心权限回归

复用 B03 的受控临时 Gitea/PostgreSQL/Caddy 实例和 C02 客户端，验证单服务器受限演示的核心 ACL。不会连接已有用户实例；固定账号名只存在于每次新建的独立实例，bootstrap 与被测只读/写入/仓库管理身份分开。

四个登录身份使用完全相同的 `write:repository,write:organization,write:issue,write:user` Token scope 和可写 SSH key，避免 scope/key 限制掩盖仓库 ACL；组织写 scope 用于确认提权请求由 ACL 拒绝。它们仍是无组织 owner/站点管理权的临时账号。bootstrap 凭据只用于建立/清理 fixture 与核对对象；实际正反请求使用对应角色。

要求 Python 3.12、Git/OpenSSH、Docker Compose 与可访问的本地 Linux Engine，以及已缓存的 [B02 锁定镜像](../../../infra/platform/images.lock.json)。不安装新 Python 依赖；交接 Schema 验证使用项目已有 `jsonschema`。

```bash
python3 -m unittest discover -s tests/integration/permissions -p 'test_*.py' -v
DOCKER_CONTEXT=default python3 tests/integration/permissions/run.py \
  --allow-disposable-write \
  --report docs/acceptance/evidence/T-D02/real-permissions.json
python3 tests/integration/permissions/check_delivery.py \
  --report docs/acceptance/evidence/T-D02/delivery-check.json
```

`DOCKER_CONTEXT=default` 是当前 WSL 的命令级选择，不修改全局 Docker context。其他电脑应核对本地 Linux Engine，不能用远程生产 Engine 运行。runner 复用原 B03 guard，因此临时 Compose project 仍以 `luojia-b03-collab-` 开头；证据明确 task_id 为 T-D02，资源不与原实例共享。

临时 fixture 支持 UID1000 或 root 操作者。root 在启动前只将本次新目录中已核对的 `app.ini` 和固定 secret 文件属主设为容器 UID/GID1000；父目录保持操作者私有的0700，文件保持0600，不增加组/其他用户权限，也不向账号授予 Docker socket。符号链接、硬链接、非规则文件、外来属主或不安全模式均拒绝。该准备只用于本次自有临时输入，不修改 B03 的主实例配置或共享凭据。

运行中只推送受审纯文本 fixture、创建临时 PR 和权限反例，不运行上传仓库代码。仅向回环地址发布 HTTPS/SSH；TLS 使用导出的本地 CA、SSH 主机 key 从自有容器读取后固定。Actions、hooks、packages、webhooks 保持关闭；没有容器 socket 或平台密钥交给测试仓库。

证据记录源 SHA、输入 hash、版本/镜像、角色、请求类型、HTTP 状态/Git 退出码、ref 与清理结果，不记录 Token、密码、私钥或私库正文。拒绝必须是权限拒绝；TLS/网络错误不能当负例成功。启动前将旧报告置 FAIL，执行失败或残留不产生通过结论。

API 出现500及以上错误时仍立即失败，不重试或接受错误作为权限拒绝；报告只增加固定服务错误类别、错误体SHA256及原有精确case/请求信息，不导出任意错误正文。本次未复现的历史500不能被描述为已经定位或修复，原失败记录应保留。

write/admin 账号通过 Gitea 原生挑战证明 SSH 私钥所有权，保护分支候选还须在提交 API 显示 `verified=true`。PR 创建后以有时间上限的 GET 等待异步合并检查，并锁定原 head SHA；未就绪直接失败，不重放合并 POST。无权合并的 405 必须精确匹配原生权限原因，并由管理角色成功合并同一个已审 PR 作正控制。

结束后只删除本次随机项目的容器/卷/网络及私有临时工作区。清理失败保留工作区并将报告标 FAIL；按报告中的精确 project/workspace 恢复，不使用全局 prune。权限成功与资源清理分别记录。

核心 ACL 与扩展权限分开：C03 会话、C06 历史报告、D09 跨服务授权需要对应服务实现后接续。本套件不证明 CI 隔离、可信合并、扫描/模型连接、生产部署或完整 AC-AUTH 通过。正式受控演示以 [T-D02 证据](../../../docs/acceptance/evidence/T-D02/README.md)和三份交接为准。
