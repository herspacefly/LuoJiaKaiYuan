# T-B05 固定样例 Actions 操作说明

本实现最初由 T-B05 交付，复用 Gitea 28.3.0 原生 Actions 与官方 Runner 6.0.0；[B05 证据](../../docs/acceptance/evidence/T-B05/README.md)保留原任务的历史源码与结果。T-A06 的受控演示修复已合入；D04 后续又补全原生取消、精确排队回执、异常 Runner 状态回收和精确 fixture 清理，当前运行字节与复验入口见 [D04 证据](../../docs/acceptance/evidence/T-D04/README.md)。A06 当轮的 source delta、严格工具/镜像锁、真实复跑及独立复核以 [A06 受审清单](../../docs/acceptance/evidence/T-A06/approved-fixtures.json)和[A06 验收索引入口](../../docs/acceptance/evidence/T-A06/README.md)为准。执行范围仍只有受审的 `actions_samples.py`、固定工作流和明确提交；不开放任意仓库、fork 或未知工作流，也不向受保护分支发布可信 `luojia/ci`。

## T-A06 修订历史与 D04 接续

T-A06 保留 B05 的原始清单、报告和交接，另以当轮清单绑定新增源码及非作者技术复核。修复包括精确候选的有界排队等待、创建 PR 前对准备 push 事件执行正超时同步队列屏障、临时资源先创建并保存身份再启动、按精确名称及已知 ID 共同查找清理，以及规范两份固定构建输入的0644权限；构建临时父目录仍0700，含凭据配置仍0600。固定样例、工作流和原镜像ID锁保持，不能改用新镜像ID掩盖不可复现构建。

临时 Gitea 使用本次专属控制面 ingress bridge，默认绑定选项及显式发布端口均为 `127.0.0.1`。该 bridge 的 `Internal=false`，用于可信控制面的回环访问，不描述为断网环境；真正的样例 job 仍运行在 B04 专用 daemon，保持 `network=none`、无Token/socket/宿主挂载。该修订不修改平台默认 bridge、原平台数据网络或服务配置。

A06 当轮受限演示真实覆盖成功、故意失败、超时、取消、清理失败/拒绝新作业/恢复、PR成功六场景及未知SHA、篡改工作流两项执行前拒绝；最终通过以A06逐项验收索引和独立复核记录为准。完整AC-CI、扫描、可信合并和生产安全仍按后续任务验收。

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

B05演练前置为A05/B03、B04共机基础探针与其非作者复核；A06另外核对本任务的六项正式前置，B05仅作CI展示条件。运行前核对专用daemon/containerd身份、原平台健康、资源余量及受审字节。按[服务器约定](../../docs/governance/server-access.md)使用Workbench；A06采集器只启动一次后台任务，之后短时只读查询状态，传输未知时不重放启动命令、不复用未知仍活跃的前台会话。

部署路径为 `/opt/luojia/b05-demo`。仅导出本任务受审源码与 B04 所用文件、`infra/platform/images.lock.json`；不复制开发机 `.local` 或凭据。官方 Runner 二进制放 `.local/gitea-runner-6.0.0`，下载 URL 和 SHA256 常量在 `actions_suite.py`。解析器使用 `controller-dependency.lock.json` 指定的 CPython 3.12/amd64 wheel，校验后放 `.local/PyYAML.whl`。服务器系统Python不含pip；首次安装时，仅在目标私有venv尚不存在的情况下创建无pip环境并运行受审离线安装器，现有可用venv不重建：

```bash
/home/herspacefly/luojia-venv/bin/python -m venv --without-pip /opt/luojia/b05-demo/.local/venv
/opt/luojia/b05-demo/.local/venv/bin/python /opt/luojia/b05-demo/infra/runner/actions_install.py
```

当前复跑在本机仓库根目录使用 A06 采集器；输出目录须为本任务内一个新目录，禁止覆盖旧 B05 或 A06 报告：

```bash
python3 docs/acceptance/evidence/T-A06/collect_ci.py --allow-disposable-write --output-dir docs/acceptance/evidence/T-A06/runs/new-ci
```

采集器先核对当前清单、独立源码复核及服务器实物，再运行已部署的精确版本。远端已完成而传输失败时，保留原失败收据，先确认本任务的启动身份、完成状态、源码和报告字节，再恢复采集并单列来源；不能把CLI失败静默改成成功或重复启动suite。

安装器只解包摘要锁定的 wheel，不执行构建钩子、不联网、不修改系统或共享 Python。镜像构建复用 B04 receipt 中与官方 manifest 绑定的本地基础镜像 ID；沿用经典 builder、禁网构建和两个固定文件的临时 context，不放宽 B04 `.dockerignore`。

演练创建独立临时 Gitea/SQLite 服务，绑定服务器 `127.0.0.1` 随机端口；不修改已有 Gitea/PG/Caddy、代理规则、配置、数据或权限。临时仓库只有本次生成的固定源码与工作流，管理员身份仅用于测试数据准备、注册和撤销。真实 HTTP 仅在本机回环可信控制面，容器 job 不联网。Actions 页面和 REST 使用原生服务，不复制 UI。

## 报告、故障和交接

`tb05-actions-report-v1` 区分 `execution`、`cleanup`、`policy_status`。只有 execution=succeeded/0 且 cleanup=clean/residue=false 才允许本固定演示 profile 记 pass；不代表安全扫描、任意代码安全或合并许可。执行成功但清理失败保留两者事实，最终 deny、暂停新作业；受控故障先拒绝一次精确容器删除，再证明第二作业被拒绝，最后精确恢复。不会制造破坏性故障或运行恶意代码。

报告附原生 run/job ID、精确 SHA、workflow 与传输 payload 摘要、镜像与工具锁、原生日志摘要、执行/清理状态和身份撤销证据。secret/SAST/SCA/恶意包与 AI 分别显示 NOT_RUN，`trusted_luojia_ci=NOT_ISSUED`。C04/C08/D04 从报告接入，不能把 Actions 绿勾直接转成可信状态或最终合并许可；完整 AC-CI 由 D04/C08 后续复验。

临时Gitea容器及专属控制面网络按精确名称、已保存ID和双标签共同核对；重命名、所有权漂移或外来端点必须拒绝假清理，删除后分别确认无残留。工作空间、原平台健康和专用runtime残留另查，只归属本任务的对象才可清理，其他任务后续创建的资源保留。`.local/run-*` 含私有测试配置、Token 与日志，只留服务器 root 控制目录，不上传仓库；正式脱敏证据保存于任务证据目录。没有广泛 prune 或未知容器清理入口。
