# T-B08 全局接收与引用保护

本实现版本 `tb08-receive-policy-v1`，只用于本轮单服务器、固定无害对象、受限入口演示。它不开放任意上传，不把 D08 报告当授权，也不声称完成 C08 的最终引用原子授权或生产部署。

## 接收链路与失败关闭

所有演示仓库在首写前由平台维护者安装两个独立文件到 Gitea 生成的 `hooks/pre-receive.d/`：

- `00-luojia-b08-sentinel` 先核对主适配文件存在、可执行且摘要正确；主适配漏装或漂移时整批拒收。
- `50-luojia-b08-receive` 一次读取完整 ref 批次，核对 SHA-1/ref/旧值、Git 对象存在与 `fsck --strict`、新引入普通 blob 大小、对象数量和解压后总量，然后把仓库/操作者、整批更新和完整可达对象元数据发给专用 Unix socket。
- root 控制器逐次重读 root 拥有、不可组写/全局写的策略与仓库 registry；实际更新必须精确匹配某个 D08 固定 packet，完整可达 OID 必须等于 D08 清单覆盖。
- D08 仍由已有 B04 专用 daemon 每次新建无网络、无挂载、只读 root 的扫描容器。B08 仅在执行成功、覆盖完整、固定 profile/roots/OID/时效一致、verdict=pass 且 B04 确认容器清理无残留后返回一次接收允许。

任何规则缺失、工具失败、超时、过期报告、来源/摘要漂移、对象或 ref 覆盖不全、未知仓库/对象、扫描阻断及清理失败都返回拒绝。hook 只输出稳定错误码，不复制密钥、对象正文、用户名密码或 D08 原始日志。仓库内容不会被 checkout、import、安装、构建或作为命令执行，也不会进入未知输入扫描容器。

Gitea 原生 `pre-receive` 委托及内部 hook 不被覆盖；同步器只维护上述两个文件。普通用户 custom hooks 保持关闭。演示开放 HTTP Git、SSH Git、Web 编辑和 REST 文件编辑入口，其中 Web/REST 的非固定写入在 ref 改变前拒绝；导入、镜像、Wiki Git、push-create、用户 hook 保持关闭。

Gitea 28.3 的内部 PR merge 不经过 Git receive hook。本轮真实实验还确认，仅设置 branch protection、关闭仓库 PR 单元或归档已有 PR 的仓库，都不足以阻止管理员 merge API 更新 ref。因此本轮从启动配置中禁用 `repo.pulls`，PR 创建和 merge API 均返回 404 且 refs 不变。这个入口是“关闭”，不是“已扫描通过”；只有未来获得并验证 Gitea 内部 ref 事务的接收前扩展点，才可重新开放。

## 首次安装与新库首写

正式操作必须先关闭所有写入口，并确认没有正在进行的 receive。不要仅安装文件后直接开放：

1. 核对 `b08-policy.json`、D08 activation/context/controller 摘要和 B04 daemon 身份。
2. 生成 root:0600 registry；每行只登记固定仓库 ID、owner/name、固定操作者 ID/name、D08 case 与权威起始 refs。未知仓库不登记。
3. 启动 `b08_admission.py serve`，只创建 root:gid1000、0660 的专用 Unix socket，不监听 TCP，不向 Gitea 挂载 Docker socket、平台数据卷或凭据。
4. Gitea 新库创建后、授予写权限或开启入口前，在服务端仓库根运行同步和验证。同步器同时冻结并核对 `receive.fsckObjects=true`、`receive.maxInputSize=536870912` 与 `transfer.fsckObjects=true`：

   ```sh
   python3 infra/platform/b08_hooks.py sync --repository-root /var/lib/gitea/git/repositories
   python3 infra/platform/b08_hooks.py verify --repository-root /var/lib/gitea/git/repositories
   ```

5. 对仓库清单与 Gitea 数据库中的全部可写普通仓库做数量/ID 对账。任一库缺失、重复、软链接、delegate 不可执行或摘要不一致，保持入口关闭。
6. 用受审正反例验证首写后才打开对应入口。本轮未登记对象仍会拒绝，因此演示结束后恢复全部写入口关闭。

同步器要求运行环境能直接访问仓库根；容器部署时由可信运维控制器使用同样的渲染/摘要逻辑复制文件，不把仓库卷提供给扫描 worker。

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

真实演练须在项目服务器 root 控制面执行，使用已核对的 D08 根与项目 Python。先由 `b08_fixture.py` 生成并验证固定 pack，再运行 `verify_b08_receive.py`。程序创建随机命名的 Gitea 临时容器、私有 socket/registry/workspace；无论成功失败都精确清理并检查 owner label 残留。报告路径必须是尚不存在的文件，防止覆盖旧证据。

完整命令和当次 SHA/结果记录在 `docs/acceptance/evidence/T-B08/`。本地 PASS 只证明协议逻辑；服务器 PASS 也仅证明本轮固定输入、实际启用入口和明确关闭的 merge 入口，不能外推任意不可信仓库、生产负载或跨机部署。

## 接口与后续角色

- C07：B08 消费 `pre-receive.d` 整批扩展点和完整 Gitea 环境；保留其“不能证明最终 ref 原子授权”的结论。
- D08：B08 只调用固定 case 控制器，并独立核对 packet/covered OID/roots/profile/时效/清理；未修改 D08 协议。
- C08：不得把 B08 receipt 当最终合并许可；C08 仍需候选、策略、nonce、防重放和最终 ref 原子授权。
- 后续 B/D：若要开放任意输入，先由 D 提供能接收可信对象快照且保持 B04 隔离的正式扫描协议，再由 B 扩展 admission；不能简单移除固定 case 比对。
