# T-B04 独立执行区与受审探针

本目录交付 `tb04-isolation-v1`：专用 ECS 虚拟机是与平台、数据库分离的安全边界；虚拟机内的短生命周期 Docker 容器只是每次探针的销毁单元，不能单独冒充独立 VM。当前只允许运行仓库内受审的 `probe.py`，不运行仓库代码、用户脚本、安装器、CI 或扫描器。

## 边界与已知限制

- 执行节点不得承载 Gitea、PostgreSQL、平台管理服务或其凭据；节点上除 SSH 管理入口外不得监听平台端口。
- 探针使用 `--network=none`、只读根文件系统、非 root `65532:65532`、丢弃全部 capability、`no-new-privileges`，不使用特权模式、host PID/IPC、宿主目录或 Docker socket。
- `/job` 与 `/tmp` 都是有大小上限的匿名 `tmpfs`；每次容器退出后随容器销毁。控制器连续运行两次不同标记，第二次看到旧标记即失败。
- 控制器需要在专用节点上以 root 调用宿主 Docker socket；该 socket只属于受审控制面，绝不进入 job。
- 当前测试 ECS 没有 `/dev/kvm`，因此不能提供嵌套 VM。正式运行不可信 CI 前必须重建/重新置备专用节点并重新验收；B04 基础通过也不等于 D04 的完整 job/fork/身份验收通过。
- `planned_job` 是下一任务的资源上限契约，不会在 T-B04 启动作业。低配测试节点更换后，应在 B05 重新评估而不是静默放宽。

## 文件

| 文件 | 用途 |
| --- | --- |
| `.dockerignore` | 仅允许固定 Dockerfile 和探针进入构建上下文，并显式排除 macOS `._*` 元数据 |
| `isolation-policy.json` | 节点、容器、网络、资源、凭据和销毁的不变量 |
| `base-image.lock.json` | 官方 Python 基础镜像的 `linux/amd64` 平台摘要；未解析时运行入口拒绝执行 |
| `Dockerfile.probe` / `probe.py` | 不含仓库代码的固定受审探针 |
| `manage.py` | 静态检查、摘要锁定构建、临时 canary、隔离/资源/超时探针、失败清理及残留检查 |
| `node_preflight.py` | 专用节点容量、Docker、安全选项、容器和监听端口的只读预检 |
| `README.md` | 目录边界、部署、检查、清理和放行规则 |
| `tests/` | 合成输入的策略变异、失败关闭和报告校验测试 |

### 部署目录命名与 AppleDouble 辅助文件

- ECS 上的正式目录固定命名为 `/opt/luojia/runner/`：`luojia` 表示本项目控制面，`runner` 表示隔离执行节点的受审控制文件；它不是仓库工作区，也不能放置用户代码。
- 正式部署文件是上表除 `tests/` 外的八项：`.dockerignore`、`Dockerfile.probe`、`base-image.lock.json`、`isolation-policy.json`、`manage.py`、`node_preflight.py`、`probe.py` 和 `README.md`。
- 从 macOS 归档解包时可能同时出现 `._base-image.lock.json`、`._Dockerfile.probe`、`._isolation-policy.json`、`._manage.py`、`._node_preflight.py`、`._probe.py` 和 `._README.md`。它们是 Finder/归档工具生成的 AppleDouble 扩展属性副本，不是代码、配置、锁文件或验收证据；控制器、Dockerfile 和探针均不读取它们。
- 上述 `._*` 文件可以安全删除，删除不会改变正式文件内容或任务行为；保留时也不得执行、提交、计入制品摘要或复制进镜像。本次测试节点按用户指令暂时保留，并在交接证据中明确标记为“可删除辅助文件”，不把它们当作运行产物。

## 本地检查（不连接执行节点）

```bash
python3 infra/runner/manage.py check
python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
python3 -m py_compile infra/runner/manage.py infra/runner/probe.py infra/runner/node_preflight.py
```

`check` 默认允许镜像摘要尚未解析，便于审查配置；部署前必须追加 `--require-resolved-image`。单元测试只使用合成策略、临时文件和替身 socket，不调用 Docker。

## 专用节点部署与动态检查

以下步骤只能在明确归属本项目、与平台分离的执行节点上进行。不得把本目录放到平台主机，也不得把平台密钥复制到节点。

1. 从官方 Docker Library 元数据解析 `python:3.12-alpine` 的 `linux/amd64` 平台摘要，将摘要和解析时间写入 `base-image.lock.json`，复核后运行：

   ```bash
   python3 infra/runner/manage.py check --require-resolved-image
   ```

2. 将本目录的受审文件部署到节点 `/opt/luojia/runner/`，目录由 root 管理且普通 job 不可写。先执行只读预检：

   ```bash
   sudo python3 /opt/luojia/runner/node_preflight.py
   ```

   `ready` 必须为 `true`。已有容器、平台监听端口、容量不足、Docker/seccomp 不可用都必须先处理，不能跳过。

3. 构建固定探针镜像。Dockerfile 的 `FROM` 使用平台摘要，控制器再记录本地不可变 image ID；运行时设置 `--pull=never`，因此不会临时漂移：

   ```bash
   sudo python3 /opt/luojia/runner/manage.py build-probe
   ```

4. 准备四个经过复核的拒绝目标。数据库和管理网应使用真实测试端点或在 job 外可确认可达的无数据 canary；元数据端点使用该云厂商正式地址；非白名单目标使用受控无害端点。当前 B02 平台仅绑定开发机回环地址，不能从 ECS 当真实端点使用，因此 `run-suite --local-canary-host` 会在 ECS 私网地址临时启动两个不读写业务数据的 TCP canary，分别代表数据库和管理网类别。控制器先证明四个目标从节点控制面可达，再运行探针，避免把“目标本来不存在”误记为隔离成功；suite 退出时无论成功失败都会关闭临时监听。

   ```bash
   sudo python3 /opt/luojia/runner/manage.py run-suite \
     --local-canary-host <ecs-private-ip> \
     --deny-target platform_database,<ecs-private-ip>,15432 \
     --deny-target platform_admin,<ecs-private-ip>,13000 \
     --deny-target instance_metadata,100.100.100.200,80 \
     --deny-target non_allowlisted_network,<reviewed-external-canary-ip>,443
   ```

   `run-suite` 使用同一个不可变 image ID 完成两轮隔离探针，并动态执行以下受控反例：CPU 忙循环必须被配额节流；内存子进程申请两倍限额必须被 cgroup 拒绝；`/job` 写入超过 tmpfs 配额必须得到 `ENOSPC/EDQUOT`；子进程数超过 PID 配额必须得到 `EAGAIN/ENOMEM`；睡眠超过墙钟上限必须由控制器超时终止。每个容器均以精确任务名/标签清理，最后任务标签容器数必须为零。`run-probe` 只保留为两轮基础隔离诊断入口，不能单独代替 B04 动态验收。

5. suite 完成后再次运行 `node_preflight.py`，确认临时 canary 监听和容器均无残留。控制器超时或探针失败时也会按唯一容器名执行 `docker rm -f`。异常恢复只清理带精确标签 `org.luojia.task=T-B04` 的本任务容器：

   ```bash
   sudo python3 /opt/luojia/runner/manage.py cleanup
   ```

不得使用 `docker system prune`、通配删除或清理未知容器。每次运行保存脱敏 JSON、命令退出码、策略/探针摘要和 canary 前置可达证明；不得保存 IP 以外的凭据、Token、完整环境值。

## 放行规则

本地检查通过只表示实现可部署。只有节点预检、四类动态拒绝、两次环境销毁、资源限额观测和 D 独立复核都通过，才可把 B04 记为基础隔离验收就绪。任何 `FAIL`、`NOT_RUN`、过期证据、镜像摘要漂移或复核缺失都不得启动 B05、扫描或用户作业。
