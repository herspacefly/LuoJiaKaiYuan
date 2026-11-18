# T-B08 全局接收与引用保护

本实现版本 `tb08-receive-policy-v1`，只用于本轮单服务器、固定无害对象、受限入口演示。它不开放任意上传，不把 D08 报告当授权，也不声称完成 C08 的最终引用原子授权或生产部署。

## 接收链路与失败关闭

所有演示仓库在首写前由平台维护者安装两个独立文件到 Gitea 生成的 `hooks/pre-receive.d/`：

- `00-luojia-b08-sentinel` 先核对主适配文件存在、可执行且摘要正确；主适配漏装或漂移时整批拒收。
- `50-luojia-b08-receive` 一次读取完整 ref 批次，核对 SHA-1/ref/旧值、Git 对象存在与 `fsck --strict`、新引入普通 blob 大小、对象数量和解压后总量；读取输入最多 1 MiB，完整 hook 受 45 秒 watchdog（额外 2 秒强制退出宽限）约束。对象遍历失败立即终止，不经管道吞掉错误。之后把仓库/操作者、整批更新和完整可达对象元数据发给专用 Unix socket。
- root 控制器逐次重读 root 拥有、不可组写/全局写的策略与仓库 registry；实际更新必须精确匹配某个 D08 固定 packet，完整可达 OID 必须等于 D08 清单覆盖。
- D08 仍由已有 B04 专用 daemon 每次新建无网络、无挂载、只读 root 的扫描容器。B08 仅在执行成功、覆盖完整、固定 activation source/image/manifest 与 profile/roots/OID/时效一致、verdict=pass 且 B04 确认容器清理无残留后返回一次接收允许。扫描控制器超时先发 SIGTERM，给 D08 的 finally 清理 10 秒机会，再按需强制终止；未知清理结果不放行。Unix HTTP 不完整请求 5 秒超时。

任何规则缺失、工具失败、超时、过期报告、来源/摘要漂移、对象或 ref 覆盖不全、未知仓库/对象、扫描阻断及清理失败都返回拒绝。hook 只输出稳定错误码，不复制密钥、对象正文、用户名密码或 D08 原始日志。仓库内容不会被 checkout、import、安装、构建或作为命令执行，也不会进入未知输入扫描容器。

Gitea 原生 `pre-receive` 委托及内部 hook 不被覆盖；同步器只维护上述两个文件。普通用户 custom hooks 保持关闭。演示仅开放 loopback HTTP Git、SSH Git、固定 Web 编辑和固定 REST 文件编辑入口，其中 Web/REST 的非固定写入在 ref 改变前拒绝。本轮没有对临时实例运行 HTTPS/TLS 验收。

Gitea 28.3 的内部 PR merge 不经过 Git receive hook。本轮真实实验还确认，仅设置 branch protection、关闭仓库 PR 单元或归档已有 PR 的仓库，都不足以阻止管理员 merge API 更新 ref。因此本轮从启动配置中禁用 `repo.pulls`，PR 创建和 merge API 均返回 404 且 refs 不变。这个入口是“关闭”，不是“已扫描通过”；只有未来获得并验证 Gitea 内部 ref 事务的接收前扩展点，才可重新开放。

## 演示入口与管理面

仅装 receive hook 不足以保护全部入口：本次评审实测普通用户可通过自动初始化新库发布尚无 B08 hook 的首个提交，也可通过 tag API 直接创建引用。原失败证据见 [review-bypass-before.json](../../docs/acceptance/evidence/T-B08/review-bypass-before.json)。

`b08.Caddyfile` 使用已锁定 Caddy 镜像，在一次性 Gitea 网络命名空间的 `127.0.0.1:3001` 提供演示入口；后端 `127.0.0.1:3000` 只供受信操作者建空库、安装策略、配置权限。两个端口均不发布到宿主机。原始 URI、方法与固定路径必须匹配，否则返回准确的 `LJ-B08-ENTRY-CLOSED` / 403；普通成员和站点管理员经相同入口均不能绕过。

允许的写路径只有 HTTP receive、固定 `contents/rest.txt`、固定 `_edit/main/readme.txt`；浏览器登录/编辑还校验 Origin。这些写入仍执行完整 hook/admission/扫描，入口名单不充当扫描通过。Git 读取与必要登录/编辑页面走明确读取路径。SSH 使用 Gitea 内置 Git 服务，并在准入安装后才交给演示操作者；没有用户 shell。

自动初始化、fork、模板、导入/镜像、branch/tag/Release API、diffpatch、上传、Wiki、LFS、附件、Packages、未知路径及编码/查询变体均默认关闭。未覆盖路径不能通过“只禁用 PR”来宣布已保护。操作者不得公开后端端口、把管理凭据交给作业，或把此固定演示配置直接替换现役平台配置。

## 首次安装与新库首写

正式操作必须先关闭所有写入口，并确认没有正在进行的 receive。不要仅安装文件后直接开放：

1. 核对 `b08-policy.json`、D08 activation/context/controller 摘要和 B04 daemon 身份。
2. 生成 root:0600 registry；每行只登记固定仓库 ID、owner/name、固定操作者 ID/name、D08 case 与权威起始 refs。未知仓库不登记。
3. 启动 `b08_admission.py serve`，只创建 root:gid1000、0660 的专用 Unix socket，不监听 TCP，不向 Gitea 挂载 Docker socket、平台数据卷或凭据。
4. Gitea 新库创建后、授予写权限或开启入口前，在服务端仓库根运行同步和验证。同步器核验完整的 Gitea delegate/native 脚本内容、类型与可执行位，拒绝软链接目录/仓库和 `core.hooksPath` 重定向；同时冻结并核对 `receive.fsckObjects=true`、`receive.maxInputSize=536870912` 与 `transfer.fsckObjects=true`：

   ```sh
   python3 infra/platform/b08_hooks.py sync --repository-root /var/lib/gitea/git/repositories
   python3 infra/platform/b08_hooks.py verify --repository-root /var/lib/gitea/git/repositories
   ```

5. 对仓库清单与 Gitea 数据库中的全部可写普通仓库做数量/ID 对账。任一库缺失、重复、软链接、delegate 不可执行或摘要不一致，保持入口关闭。
6. 用受审正反例验证首写后才打开对应入口。本轮未登记对象仍会拒绝，因此演示结束后恢复全部写入口关闭。

同步器绑定本轮精确 Gitea 28.3 镜像生成的 bash 脚本、`/usr/local/bin/gitea` 和 `/etc/gitea/app.ini`；其他版本或路径先重新审查模板，不自动接受未知脚本。同步器要求运行环境能直接访问仓库根；容器部署时由可信运维控制器使用同样的渲染/摘要逻辑复制文件，不把仓库卷提供给扫描 worker。

root 控制面可以同步 Gitea 用户拥有的仓库：正式 CLI 的每次 Git 调用仅以命令参数临时信任当前已盘点仓库的精确绝对路径，忽略调用方、全局和系统 Git 配置，不写入全局 `safe.directory` 或使用通配符。只读取/修改该仓库的本地配置，拒绝符号链接、硬链接及非普通 `config` 文件。Git 原子替换 `config.lock` 后，同步器在成功、非零退出及超时路径恢复原 `config` 的 uid、gid 和权限位；恢复失败即拒绝，不输出 PASS。维护窗口仍须关闭全部写入口并停止 receive，不支持与其他配置写入者并发执行。若旧版同步已把配置改为 root 所有，先从可信备份或部署记录核实并恢复正确元数据；新版只保留执行前状态，不猜测历史所有者。

## 重同步、升级与恢复

Gitea 官方 hook 重同步可能重建生成的 hook。维护窗口依次执行：关闭入口、备份并校验平台策略/registry、运行 Gitea `admin regenerate hooks`、再次 `sync`/`verify`、复跑密钥/大 blob/多 ref 拒绝与干净首写，然后才开放。不能只看文件仍存在。

版本升级使用相同顺序，另需在待升级的精确 Gitea 镜像内容 ID 上重新验证 C07 扩展点和本套 SC-01–09；没有已审新镜像时不做“模拟升级通过”，继续关闭写入口。本轮真实演练只记录当前镜像重启和 hook 重同步，不把它们写成跨版本升级。

空白恢复先恢复数据库和仓库对象，但保持 HTTP/SSH/Web/API/merge 写入关闭；启动 admission，重建全部平台 hook 并全量对账；针对每个恢复库核对 refs 与 registry/D08 绑定，复跑负例后才开放。若 policy hook 遗失但 sentinel 存在，receive 会拒绝；若两者都无法证明存在，则只能由入口门禁保证仓库不可写，不能依赖事后 webhook 撤回。

## 本地检查与真实演练

本地协议/策略替身不执行 Docker 或扫描器：

```sh
python3 -m unittest discover -s infra/platform -p 'test_b08*.py' -v
python3 -m py_compile infra/platform/b08_admission.py infra/platform/b08_hooks.py infra/platform/b08_fixture.py infra/platform/verify_b08_receive.py
sh -n infra/platform/b08_hook.sh infra/platform/b08_sentinel.sh
```

跨 UID 回归须在本地隔离测试环境以 root 运行同一组 unittest；普通用户会明确跳过 12 项 root 用例，不作为跨 UID 通过。测试只在自动清理的临时裸仓库中使用 uid1000/gid1002、0600 配置，通过正式 CLI 执行两次 sync 和 verify，并降权到原 uid/gid 检查实际 Git 可读性；无需服务器、Docker 或 Gitea 凭据。本次 B07 复用 PR #37 R2 修复，服务器 root 新测结果保存在 [B07 证据](../../docs/acceptance/evidence/T-B07/README.md)。此回归不等于真实 Gitea PR API 联调。

真实演练须在项目服务器 root 控制面执行，使用已核对的 D08 根与项目 Python。先由 `b08_fixture.py` 生成并验证固定 pack，再运行 `verify_b08_receive.py`。程序创建随机命名的 Gitea/Caddy 临时容器、私有 socket/registry/workspace；无论成功失败都精确清理并检查 owner label 残留。报告路径必须是尚不存在的文件，防止覆盖旧证据。

冷恢复演练只覆盖临时仓库文件与 hook：先停 HTTP 入口并关闭 SSH，恢复到空路径，故意遗漏两个策略 hook，验证核验失败，重装并核验后才重开入口，再测密钥拒绝和 SSH 干净首写。它不代替 B06 数据库、ACL、PR、RPO/RTO 的整平台恢复。

完整命令和当次 SHA/结果记录在 `docs/acceptance/evidence/T-B08/`。本地 PASS 只证明协议逻辑；服务器 PASS 也仅证明本轮固定输入、实际启用入口和明确关闭的 merge 入口，不能外推任意不可信仓库、生产负载或跨机部署。

## 接口与后续角色

- C07：B08 消费 `pre-receive.d` 整批扩展点和完整 Gitea 环境；保留其“不能证明最终 ref 原子授权”的结论。
- D08：B08 只调用固定 case 控制器，并独立核对 packet/covered OID/roots/profile/时效/清理；未修改 D08 协议。
- C08：不得把 B08 receipt 当最终合并许可；C08 仍需候选、策略、nonce、防重放和最终 ref 原子授权。
- 后续 B/D：若要开放任意输入，先由 D 提供能接收可信对象快照且保持 B04 隔离的正式扫描协议，再由 B 扩展 admission；不能简单移除固定 case 比对。
