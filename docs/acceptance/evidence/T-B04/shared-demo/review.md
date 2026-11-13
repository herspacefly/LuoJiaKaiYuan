# T-B04 本轮独立技术复核

决定：**APPROVED**。被验证运行代码：`05d7d015f3307299c56012d62d7e90a59d069310`。范围仅为单服务器固定受审无害探针演示。

## 实际评审者与独立性

- 非作者 AI `/root/requirements_audit`：复核 lifecycle/demo/setup/runtime/platform 复用部署、公共说明及最终原始材料。该代理没有编写这些运行模块或证据采集脚本；其本人写过 admission，故该部分由另一代理独立核验。
- 非作者 AI `/root/cohost_platform`：独立复核 admission，实际运行 21 项测试和实物准入；代码摘要 `e9b81a36c3172ea6c63aa973c43f22166c90b54f21d918e937899b458ea31bd2`，当前规范化策略摘要 `995131c4682510eeacc50f5b6d2f641a3f0d7a026303ceac6d55f1856aec7deb`。该代理编写的平台部署脚本已由前一代理独立核验。

本记录转写两位代理的真实结论，不是 D 人类签署、GitHub Approve 或作者自称独立。用户专项自主合并/结项授权见 [user-authorization.md](user-authorization.md)。

## 代码与检查

根执行者在最终代码上运行 118 项单元/可信 subprocess 替身，全部 PASS。独立评审者另实际运行过 116 项完整检查，并对后续配置差异运行 6 项 runtime 回归及 7 项自动回收等待回归；准入由另一非作者执行 21 项和实物自查。未将这些测试描述为真实 job/扫描验收。

复核确认：实际 API/CLI 内强制准入；四类拒绝覆盖、完整 JSON/日志和实际隔离配置缺一不放行；清理归属精确；取消标记和墙钟计时回归成立；审计/清理失败暂停；global lock 不随 state_dir 改变；私有 containerd 和 Docker 的配置、生效值及启动回收依赖一致。配置兼容失败与修复见 [incident.md](incident.md)。

## 最终证据复核

评审者实际运行只读断言检查，未冒称亲自远端重跑：

- [after.json](after.json) 的 28 个文件 hash/uid/mode 与当前本地实物一致，B02 六个源文件摘要也一致。
- [cohost-suite.json](cohost-suite.json) 的 5 个环境 ID 各不相同：两轮隔离与资源检查成功、超时与取消状态正确，全部 clean/zero residue；成功原始日志与 report 等值，并由真实报告验证器复算。
- 四类目标先在控制面可达，job 内均 `ENETUNREACH`；第二环境无旧标记；0.5 CPU、128 MiB 内存、32 PID、8 MiB tmpfs 的动态拒绝证据完整。
- [restart.json](restart.json) 记录自动单元 `active/exited/success`，精确回收一个孤儿；没有用手动回收替代自动成功。事后专用容器、卷均为零，无 pause。
- Docker/containerd 地址、数据根及 namespace 与平台分开；四个单元 enabled，2 GiB loop backing file 与运行池限额有实物记录。
- 三个平台容器的原 ID 和健康在初始部署、suite、重启与事后材料中一致；中途恢复平台控制接口的动作已诚实记录。

结论不扩大为 B05 工作流、扫描器、模型、生产或任意不可信代码安全通过。宿主崩溃未真实实施，对应边界以替身/受控执行组件验证；不把它列为本轮额外部署待办。
