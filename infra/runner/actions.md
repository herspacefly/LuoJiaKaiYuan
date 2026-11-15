# T-B05 固定样例 Actions 操作说明

本任务复用 Gitea 28.3.0 原生 Actions 与官方 Runner 6.0.0。执行范围只有本目录受审的 `actions_samples.py`、固定工作流和明确提交；不开放任意仓库、fork 或未知工作流，也不向受保护分支发布可信 `luojia/ci`。本轮源码与实测状态见 [T-B05 证据](../../docs/acceptance/evidence/T-B05/README.md)。

## 控制面和作业边界

原生 Runner 的 host 标签仅执行逐字审定的桥接命令，无 checkout、第三方 action、仓库 shell 脚本、任意表达式、服务或 Docker action。`actions_rpc.py` 在 FetchTask 回复进入 Runner 之前验证整条 protobuf 消息；`actions_demo.TaskGate` 验证实例/仓库 ID、触发者、精确 head、workflow 来源 SHA、原始文件摘要及完整规范化 payload。Gitea 会加入 `if: always()` 和默认 job 名，不能直接用原 YAML 文件摘要比较传输 payload。

桥接入口具有每会话独立随机身份，公开 SHA/run ID 只是查询键。实际样例始终由 `ActionsSampleController` 复用 B04 的创建、配置核验、全局并发锁、五秒超时、取消、日志、销毁、journal/audit 和恢复。样例容器 UID/GID 65532、只读根、断网、无宿主挂载/运行时 socket/平台目录/凭据；每次新容器和 tmpfs。固定样例源码同时写入精确候选，执行前核对其内容摘要与镜像内源码一致。

Runner 身份、仓库注册 Token、Gitea 原生任务 Token 和桥接身份全部留在可信控制面。任务回复自带的 `GITHUB_TOKEN`、`GITEA_TOKEN` 只有同时等于服务端 `context.token` 才允许进入原生 Runner，其他 secret、vars、needs 一律拒绝；这些 Token 不传入 B04 容器。`permissions:` 不能提供这里的安全保证。

上游语义逐版核对：[Gitea 任务生成与 workflow 改写](https://github.com/go-gitea/gitea/blob/v28.3.0/services/actions/task.go)、[原生任务 Token 注入](https://github.com/go-gitea/gitea/blob/v28.3.0/models/secret/secret.go)、[Runner 6.0.0 发布说明](https://blog.gitea.com/release-of-runner-6.0.0/)。

每次使用 repo-scoped ephemeral Runner，并在会话结束显式确认服务端已删除身份。锁定 Gitea 版本运行期间实施单任务锁，完成状态更新触发身份删除；不是进程退出就代表撤销。旧 UUID/Token 的真实 RPC 必须得到明确 `unregistered runner`。该版本的 grpc/Connect 适配可能返回 HTTP 500/unknown；只有精确认证失败文本匹配才计为撤销，普通 500 不通过。

## 本地验证

仅控制器需要 PyYAML，版本和全部发行摘要锁在 `requirements-actions.lock`；本机可使用已有 `uv` 创建被忽略环境：

```bash
uv venv --python python3 infra/runner/.local/venv
uv pip install --python infra/runner/.local/venv/bin/python --require-hashes -r infra/runner/requirements-actions.lock
infra/runner/.local/venv/bin/python -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
infra/runner/.local/venv/bin/python -m py_compile infra/runner/actions*.py
```

测试使用合成 protobuf、HTTP/subprocess 替身和回环服务，不代替真实 Gitea。`fixtures/` 是导入测试仓库的受审材料，不在协作库根目录安装自动执行工作流。

## 同机真实演练

前置为 A05/B03、B04 共机基础探针与其非作者复核；核对当前专用 daemon/containerd 身份、原平台健康与资源余量。按 [服务器约定](../../docs/governance/server-access.md) 使用 Workbench，同一个远端会话内顺序执行，长任务不复用活跃会话。

部署路径为 `/opt/luojia/b05-demo`。仅导出本任务受审源码与 B04 所用文件、`infra/platform/images.lock.json`；不复制开发机 `.local` 或凭据。官方 Runner 二进制放 `.local/gitea-runner-6.0.0`，下载 URL 和 SHA256 常量在 `actions_suite.py`。解析器使用 `controller-dependency.lock.json` 指定的 CPython 3.12/amd64 wheel，校验后放 `.local/PyYAML.whl`。服务器现有 Python 不含 pip；创建任务私有的无 pip venv 后运行受审离线安装器：

```bash
/home/herspacefly/luojia-venv/bin/python -m venv --without-pip /opt/luojia/b05-demo/.local/venv
/opt/luojia/b05-demo/.local/venv/bin/python /opt/luojia/b05-demo/infra/runner/actions_install.py
/opt/luojia/b05-demo/.local/venv/bin/python /opt/luojia/b05-demo/infra/runner/actions_suite.py --report /opt/luojia/b05-demo/real-results.json
```

安装器只解包摘要锁定的 wheel，不执行构建钩子、不联网、不修改系统或共享 Python。镜像构建复用 B04 receipt 中与官方 manifest 绑定的本地基础镜像 ID；沿用经典 builder、禁网构建和两个固定文件的临时 context，不放宽 B04 `.dockerignore`。

演练创建独立临时 Gitea/SQLite 服务，绑定服务器 `127.0.0.1` 随机端口；不修改已有 Gitea/PG/Caddy、代理规则、配置、数据或权限。临时仓库只有本次生成的固定源码与工作流，管理员身份仅用于测试数据准备、注册和撤销。真实 HTTP 仅在本机回环可信控制面，容器 job 不联网。Actions 页面和 REST 使用原生服务，不复制 UI。

## 报告、故障和交接

`tb05-actions-report-v1` 区分 `execution`、`cleanup`、`policy_status`。只有 execution=succeeded/0 且 cleanup=clean/residue=false 才允许本固定演示 profile 记 pass；不代表安全扫描、任意代码安全或合并许可。执行成功但清理失败保留两者事实，最终 deny、暂停新作业；受控故障先拒绝一次精确容器删除，再证明第二作业被拒绝，最后精确恢复。不会制造破坏性故障或运行恶意代码。

报告附原生 run/job ID、精确 SHA、workflow 与传输 payload 摘要、镜像与工具锁、原生日志摘要、执行/清理状态和身份撤销证据。secret/SAST/SCA/恶意包与 AI 分别显示 NOT_RUN，`trusted_luojia_ci=NOT_ISSUED`。C04/C08/D04 从报告接入，不能把 Actions 绿勾直接转成可信状态或最终合并许可；完整 AC-CI 由 D04/C08 后续复验。

临时 Gitea 容器按名称、ID 和双标签核对后删除；工作空间、原平台健康和专用 runtime 残留另查。`.local/run-*` 含私有测试配置、Token 与日志，只留服务器 root 控制目录，不上传仓库；正式脱敏证据保存于任务证据目录。没有广泛 prune 或未知容器清理入口。
