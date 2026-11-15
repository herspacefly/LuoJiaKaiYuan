# T-D04：受限 CI 隔离回归

仅验证单服务器、团队受审固定无害源码/精确提交/工作流；job 使用现有 B04 专用 Docker/containerd。不是生产、任意上传代码或完整 AC-ISO/AC-CI 通过。完整结果与未完成项见 [D04 证据](../../../docs/acceptance/evidence/T-D04/README.md)。

## 本地可信检查

复用 B05 的 `controller-dependency.lock.json` / `requirements-actions.lock`，没有新增依赖或修改 B 锁文件。CPython3.12/amd64 环境可不依赖 pip：

```bash
python3 tests/integration/ci_isolation/prepare_local.py
PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py' -v
python3 tests/integration/ci_isolation/check_delivery.py --report docs/acceptance/evidence/T-D04/static-report.json
```

`jsonschema` 使用项目已有文档检查环境；本次系统已安装。`prepare_local.py` 只下载现有摘要锁定的 PyYAML6.0.3 wheel，验证大小、摘要与解包路径，不执行安装脚本，内容留在被忽略的 `.local/`。第一次 `venv` 因系统缺 ensurepip 失败，已采用此标准库路径，不改系统 Python。

- `test_admission.py`：真实 protobuf 解码 → TaskGate → 回环 HTTP bridge；执行控制器明确替身。固定仓库、SHA、actor、fork/审批、高权触发器、浮动 action/image、cache/artifact/额外 secret、重放拒绝；原生 Token 不进入生命周期 binding。
- `test_runner_fixes.py`：在临时副本应用 B 补丁，再验证取消、精确排队和失败关闭；不改 `infra/`，不执行 Docker。
- `test_observation.py`：输入有界、IP字面量、凭据路径、宿主运行拒绝。
- `test_evidence.py`：伪造绿灯、漏覆盖、摘要漂移和评审缺失等合成记录审计。
- `check_delivery.py`：核对实测覆盖、当前运行字节与交接；真实缺项或 FAIL 不放行。人的独立决定缺失，始终 `acceptance_ready=false`。其 PASS 仅指材料完整性，不是又一次服务实测或评审身份认证。

## 真实检查与身份含义

先读[服务器约定](../../../docs/governance/server-access.md)。在已核验资源余量、运行字节、平台身份和非作者技术复核后，运行既有 B04 `demo.py suite` / `restart_probe.py`，再运行 D04 的 `real_suite.py`。只在专用演示路径以可信控制面执行：

```bash
/opt/luojia/d04-review-20261115/b05/.local/venv/bin/python /opt/luojia/d04-review-20261115/tests/integration/ci_isolation/real_suite.py --report /opt/luojia/d04-review-20261115/real-results.json
```

源码需从当前已审提交导出本目录的 `job_probe.py`、`real_suite.py`、`collect_environment.py`；不能打包 `.local/`、成员凭据或其他任务。先核对服务器 B04/B05 与当前基线摘要和官方 Runner 二进制 SHA256，再运行。根目录受控 `collect_environment.py --report <新文件>` 只采集白名单源码摘要、运行时、资源与残留，不读取秘密。

`job_probe.py` 仅由受审控制器在现有 B05 固定 sleep job 中执行；UID65532，最多四个 IP/TCP 连接×0.15秒，不请求元数据 HTTP，只尝试打开/立即关闭实际注册配置路径，不读取凭据字节。采用内建 `_socket` 直接对 IP 连接，避免名称解析；使用 `-I -S`，不加载 site 或提交代码。结果以有界 Python 字面量返回，由控制面 `ast.literal_eval` 解析。额外固定 `/bin/sleep 20` 由控制器 `exec -d` 创建，用宿主 PID+启动 ticks 在移除后复查；这是容器额外进程/PID命名空间回收，不伪称 sample Python 父子关系。没有延长5秒作业预算。

Gitea 原生 task Token 留在可信控制面。实测自身 status/refs 可写，必须记录 `native_token_least_privilege=false`；job 的有效权限是“无 Token、无网络、无 socket/平台卷”。该结论不得用于将原生 Token 注入 job 的配置。API 正控防止把不存在的端点当权限拒绝。

`native-cancel-only` 抑制旧 B05 测试中的手动 Event.set，保留真实 API 取消，以揭示控制面联动缺口；不删除反例。`runner-fixes.patch` 已按当前用户明确授权应用于两个B文件，并在D04私有源码副本复验；共享B05目录有并行改动，未覆盖。

## 真实缺陷与清理

本轮已发现专用 daemon 重启后平台默认 docker0 消失，现有平台容器健康不能证明新建容器功能正常。D04 用独立随机名、双标签的独立普通 bridge 测试网络（`internal:false`，仅可信 Gitea）仅承载可信临时 Gitea，job 继续 `network=none`；该绕行标 `known_runtime_network_defect=true`，总体保持 FAIL，不冒充修复。

清理限精确 fixture/container/network ID、名称、标签及 D04 私有挂载路径。partial create、清理失败均保留真实证据；未知归属不删。禁止 prune、平台重启/网络修复、共享 socket 或危险 payload。临时 root 私有目录含测试凭据/原始日志，不下载入库；只导出已审脱敏 JSON。服务器路径及原有平台/运行时必须保留，后续由授权任务处理缺陷与复验。
