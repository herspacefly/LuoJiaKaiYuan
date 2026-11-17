# T-B04 单服务器受限容器演示

T-B05 的固定工作流、官方 Runner 过滤控制面和受限样例适配器见 [Actions 操作说明](actions.md)。D04当前真实身份/隔离/销毁回归及运行时网络修复见[D04证据](../../docs/acceptance/evidence/T-D04/README.md)。下文描述 B04 基础接口及默认关闭边界；B05 的实际就绪状态和结果独立记录，不由 B04 PASS 推导。

当前路线为 `tb04-shared-demo-v2`：受控 Gitea/PostgreSQL/Caddy 与专用 CI Docker daemon 共机。只执行本目录固定受审的 `probe.py`，无仓库 checkout、任意 workflow、上传代码、扫描器或 B05 Actions 执行入口。容器共享宿主内核，本次结论只覆盖固定无害输入的演示，不扩大为生产或任意不可信代码安全。

PR #18 保留原独立节点历史证据；新版证据放在 [shared-demo](../../docs/acceptance/evidence/T-B04/shared-demo/)。PR #16 的 KVM 方案由当前路线替代，不引入第二后端。A05/B02 是已合并依赖；B02 的旧本机结果不能代替本轮服务器共机结果。

## 执行边界

| 对象 | 本轮限制 |
| --- | --- |
| 平台 | 原 B02 锁定镜像及关闭入口配置；原 Docker daemon；HTTPS 仅 `127.0.0.1:8443`，DB 不发布；Actions/仓库写入口保持关闭 |
| 专用执行运行时 | `unix:///run/luojia-b04/docker.sock`，root 专用目录；数据根 `/var/lib/luojia-b04`；独立 containerd/exec-root；专属预建桥 `lj-b04-ci`，无 job 端点；不修改 iptables 或开启转发 |
| 总预算 | 执行池 1 GiB、0.75 CPU、256 tasks；2 GiB ext4 loop 文件系统限制全部镜像/日志/可写层；单作业并发 1；平台另有 1.5 GiB/1 CPU 资源池 |
| job | 每次随机环境 ID、新容器与匿名 tmpfs；UID/GID 65532；只读根、cap-drop ALL、NNP、默认 seccomp；无宿主挂载/socket/平台凭据；网络为 `none` |
| 作业空间 | `/job`、`/tmp` 均有容量上限、noexec/nosuid/nodev；CPU/内存/PID/文件描述符/时长分别有界；日志轮换至单份 256 KiB |
| 准入 | 作业外固定仓库 URL、精确 source SHA、`probe.py` 摘要及三份配置摘要；fork、未知 SHA、workflow/配置漂移、缺材料拒绝 |
| 回收 | task+owner+environment+job 标签与名称逐项核对；正常/失败/取消/超时均销毁并复查；SIGKILL/启动时收回孤儿；禁用广泛 prune |

`network=none` 比当前需要的 job 出口更严格：必要的 Gitea 健康读取由作业外控制器完成，job 不取源码、不回传平台状态、不持有 Token。后续 B05 若要源码/结果通路，应在控制器受审路径或另审网络代理实现，不直接给 job 开网或挂宿主 socket。本轮不宣称源码获取和可信结果上报已经实现。

`admission.py` 是实际执行 API 的硬前置；`Controller.run_probe` 和 CLI 均检查外置策略与实物摘要。准入摘要不是扫描或 AI 评分。策略由 root 控制，不进入 job。`controller.json` 另绑定专用 daemon ID、数据根和本地不可变镜像 ID；镜像标签与准入材料必须一致。运行时还必须报告 `/run/luojia-b04/containerd.sock` 和 `luojia-b04` namespace；若自动选中平台 containerd，实际执行 API 在创建前拒绝。

## 文件与可信控制面

- `lifecycle.py`：创建→就绪核验→启动→完成/取消/超时→日志→销毁→残留检查；独立持久 journal/audit 和运行时全局锁。
- `demo.py`：锁定基础镜像导入、离线固定镜像构建、外置准入、共机固定探针 suite。
- `restart_probe.py`：只杀本任务控制器子进程并重启专用执行 daemon；比较宿主接口、地址、全表 IPv4/IPv6 路由和策略规则、平台网络、原容器及可用防火墙导出，运行默认 bridge 正控；不重启宿主或平台。
- `runtime_network.py`：维护精确归属的预建私有桥及 root 私有回执；启动前检查、冲突/漂移拒绝及精确回滚。修复背景、地址影响和维护步骤见 [运行时网络维护](runtime-network.md)。
- `runtime/`、`setup_runtime.py`：专用 Docker/containerd 进程、独立 containerd socket/namespace、资源 slice、有界文件系统和自动回收服务。挂载前拒绝非空目录，核对 ext4/loop backing file/安全选项，不遮蔽其他数据。
- `deploy_platform.py`：复用原 `infra/platform/` 已合并文件，在 `/opt/luojia/b04-platform` 初始化独立演示凭据和预算 override；不修改原模块。UID1000 只初始化私有文件，不获 Docker socket 权限。
- `Dockerfile.probe`、`base-image.lock.json`、`isolation-policy.json`：固定源码/官方基础镜像摘要/资源不变量。
- `manage.py`：保留探针校验函数和 `check`；旧运行 CLI 已拒绝，不能绕新版准入进入平台 daemon。`node_preflight.py` 仅为旧独立节点诊断，不作为新版共机准入。

控制器拥有专用运行时权限，绝不将其暴露给 job。镜像准备阶段只在平台 daemon 拉取/导出锁定内容；job 和受审镜像构建均使用专用 daemon。`docker save/load` 可能丢失 RepoDigest，准备流程先从官方 manifest 锁定引用解析内容 ID，再比较导入 ID，离线 `FROM` 使用该不可变 ID；报告同时保留官方 manifest 和内容 ID。不能据此声称已验证所有上游发布者签名。

T-B06 维护前可调用 `lifecycle.py ... pause`：它在同一控制器全局锁内先落盘暂停标记，只精确回收 T-B04+owner 标签及名称完全匹配的容器，并复查零残留；失败保持暂停。维护结束后仍只用既有 `recover` 入口恢复，它会重验 daemon、镜像/策略、精确残留后才清除暂停。完整备份顺序见[一致备份与空白恢复](../platform/backup-recovery.md)。

## 本地检查

```bash
python3 infra/runner/manage.py check --require-resolved-image
python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
python3 -m py_compile infra/runner/*.py
```

测试只使用可信合成文件和明确 subprocess 替身，覆盖未知提交/fork/缺材料、镜像/配置漂移、启动/日志失败、挂载/seccomp/tmpfs 漂移、取消/超时、中断、重复销毁、重启、清理/审计失败和并发。替身通过不等于共机动态通过。

## 共机部署与复验

先读 [服务器访问约定](../../docs/governance/server-access.md)，使用 Workbench。长命令不要复用同一活跃 session；显式指定本任务会话并将长任务输出存入私有日志。只接收完整结果/退出码，空输出不算通过。

1. 从已审 source SHA 导出本目录（排除 `.local/`、`controller.json`、缓存），放入 root 控制的 `/opt/luojia/b04-demo/infra/runner`。原平台文件从已合并 `infra/platform/` 导出至 `/opt/luojia/b04-platform`。不要复制开发机凭据。
2. 用 [准入封存命令](admission.py) 记录明确 source SHA。封存不会批准任意代码，也不代替独立复核。探针/配置变化须重新审查、封存和验证。正式命令：

   ```bash
   python3 infra/runner/admission.py --seal --source-commit <被审代码SHA>
   ```

3. 在当前演示服务器使用已有 Python 3.12，系统 Python 不替换：

   ```bash
   /home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/setup_runtime.py
   /home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/deploy_platform.py
   /home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/demo.py prepare --report /opt/luojia/b04-demo/image-receipt.json
   ```

   平台初始化只在首次创建凭据，复跑不轮换。锁定镜像存在时不重新下载；未存在时真实拉取失败必须停止。平台凭据在 `/opt/luojia/b04-platform/.local/secrets`，只交注入位置；不输出文件内容。

4. 固定基础 suite 与受控重启：

   ```bash
   /home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/demo.py suite --report /opt/luojia/b04-demo/cohost-suite.json
   /home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/restart_probe.py --report /opt/luojia/b04-demo/restart.json
   ```

   suite 从已核验平台项目取得真实 DB/Gitea 地址；先证明控制面 TCP 与 Gitea 健康路径可达，再在断网 job 中验证 DB、管理监听、云元数据和临时无数据 canary 均拒绝。元数据只做 TCP 连接，不请求凭据。两轮环境标记、CPU 节流、内存/PID/tmpfs 超额拒绝、墙钟超时及取消均必须实际通过。结束后平台三个容器身份/健康不变，临时 canary 关闭，任务容器为零。

5. `setup_runtime.py` 启用专用 mount/containerd/Docker/recover 单元。`luojia-b04-recover.service` 在专用 daemon 启动/重启时先回收精确归属孤儿。正式控制器每次启动也应调用 `startup_recover()`。源/镜像漂移时可清理已核实归属残留，但保持拒绝新作业。

## 清理与故障

```bash
/home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/demo.py recover
```

状态目录 `/var/lib/luojia-b04-controller` 含 `journal.json`、`audit.jsonl` 和失败时的 `paused.json`。执行状态、清理状态、最终策略状态独立记录；清理失败永远不能成为 pass。审计容量耗尽、runtime 不可达或归属不明都拒绝并保留现场，只有显式恢复确实成功才解除 pause。禁止 `docker system prune`、通配 rm 或删未知容器。平台数据卷、凭据、正式证据和当前运行时不属于临时清理对象。

B05 的监听器、线程和工作目录初始化均在清理作用域内；未启动的 HTTPServer 只关闭 socket，避免 `shutdown()` 等待不存在的服务线程。`session-cleanup.json` 是本次调用独立原子写入的最终收尾回执。D04 持有前一文件的描述符并验证新文件身份、私有权限、PASS/空错误列表及任务回执一致性；缺失、旧文件或写入失败均拒绝。原生 Runner 中断的预期异常不能覆盖该失败，执行与容器清理事实仍分别保留。

本轮依据用户专项自主合并授权，由非作者 AI 做技术复核；人类 D 签署单独记真实状态，不冒签。B05 只可在本轮基础结果接收后接续其独立任务，不由 B04 启动。完整产品、任意上传代码和生产安全均不在本次完成声明中。

Docker 多 daemon 参数及默认 seccomp 依据：[dockerd](https://docs.docker.com/reference/cli/dockerd/#run-multiple-daemons)、[seccomp](https://docs.docker.com/engine/security/seccomp/)。
