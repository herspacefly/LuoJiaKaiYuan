# C07 单服务器真实能力实验

2026-11-13，受验代码 `a72990945b9311238037a76e199edf5561ff6b7a`，继续原 PR #14。结论为 **接收扩展点有固定输入证据；原生同名状态与 pre-receive 先读后写不能作为可信合并门禁，完整保护保持 NO_GO**。这是能力实验，不是 AC-PUSH/AC-GATE 或生产安全验收。

| 材料 | 真实结果与限制 |
| --- | --- |
| [unit-tests.txt](unit-tests.txt) | 68 项本地单元/协议替身/可信 Git 回归通过，无扫描或模型调用 |
| [experiment.json](experiment.json) | B04 专用 daemon、Gitea 28.3.0/Git 2.54.0、固定镜像、590-byte D03 pack、普通 writer、随机临时实例；所有通信限容器 loopback |
| 接收与生命周期 | 干净首写通过；违规历史及 allow+deny 混合批次整组拒绝；重同步和进程重启后仍拒绝。维护 hook 使用可执行 tmpfs，仓库自定义 hook 关闭 |
| API 文件 | 相同 writer 创建文件正控 201；受审拒绝 hook 返回明确标记与 403，引用不变。没有据此推断 Web UI 全覆盖 |
| 状态与候选 | 错 head_commit_id 返回 409；准确 head 可合并。普通 writer 以 luojia/security 同名写 success 后原生合并 200，正式 main 改变，证明来源不能只认名称 |
| 原子边界 | pre-receive 检查后移动依赖 head，目标仍更新，推翻该先读后写方案；Git 单 ref CAS 正控拒绝错误旧值。不宣称所有正式扩展方案均不可行 |
| 固定故障注入 | 超时/依赖不可用/预算故障经真实 receive 拒绝且引用不变；结果标 PASS_FIXED_FAULT_INJECTION，不是扫描器或真实大对象阈值验收 |
| [closed-entries.json](closed-entries.json)、[closed-after.json](closed-after.json) | 原平台 19 类 HTTP 写路径均由准确维护标记 403 拒绝；同 origin 版本/健康正控 200，SSH 配置关闭且无发布端口；原容器 ID/镜像保持，健康复验通过 |
| [entry-inventory.json](entry-inventory.json) | 21 入口/37 案例逐项区分真实运行、关闭、配置、故障注入和 NOT_RUN；目录数量不是通过数 |
| [source-review.md](source-review.md)、[admission.json](admission.json) | 真实非作者运行前复核，外置准入绑定实际源码/对象/镜像/daemon/审查摘要。独立最终材料复核另记，不冒签 B/D 人类 |
| [incident.md](incident.md)、[history/](history/) | 首次准入/UID、noexec 与工具兼容失败原样保留，最终成功不覆盖历史失败 |

[能力边界与替代方案](../../../../contracts/c07-experiment/capability-decision.md)逐项列出 head/base/tree/old-ref/policy/batch/nonce/有效期。复杂许可状态机、reference-transaction/唯一写者适配、真实扫描、升级和空白恢复并未在此实现或冒充通过。未覆盖的写入口保持关闭；B08/C08 若采用正式适配，必须另交全部写者及竞态、重放、管理旁路证据。

## 复跑

从仓库根运行本地检查：

```sh
PYTHONPATH=services/integration/c07 python3 -m unittest discover -s services/integration/c07/tests -v
python3 docs/acceptance/evidence/T-C07/check_static.py
PYTHONPATH=services/integration/c07 python3 -m boundary_probe coverage --report .local/c07-coverage.json
```

最后命令退出 2 是预期，通用 coverage 不授予生产权限。真实服务器实验为受信操作者控制器，不能作为任意用户 job 执行：按 D03 已审生成器生成/核验对象，仅打包 ALLOW/DENY 可达的三个固定提交；由非作者复核精确源码和配置，生成 operator 所有且不可组/其他写的外置准入，绑定 fixture pack、daemon、镜像及 review 文件摘要。传输不包含平台凭据或卷。

```sh
/home/herspacefly/luojia-venv/bin/python server_experiment.py \
  --daemon-id 8c298ed1-2c1c-4681-80df-0564c5a3e3ad \
  --fixture-pack fixture.pack --admission admission.json --report experiment.json
```

B04 原有固定 probe 准入配置保持；本次 C07 维护实验使用另行复核、外置摘要绑定的固定控制器，不声称旧 B04 已开放任意工作流。容器无网络/宿主目录/socket/公开端口，UID1000、只读根、cap-drop ALL/NNP、384 MiB/0.5 CPU/PID128；测试管理动作在受审操作者控制面完成，不把平台管理员身份给作业。临时容器和 tmpfs 已清除，正式证据保留；源码变化需重新审查/绑定/验证。

合并与清理已完成：PR #14 Squash 提交 `00473eb517547bca39853814cc88ec64bdd9e5fd`，C07 两端任务分支、临时目录和专用 runtime 测试镜像已按[精确计划](cleanup-plan.json)删除，平台原 ID/卷/凭据保留且健康。见[收尾](closeout.json)和[服务器收据](server-cleanup.json)。任务历史保存为[Base64 bundle](task-history.bundle.base64)，可解码后 `git bundle verify`/恢复任务 ref；原验证成功摘要在计划中。
