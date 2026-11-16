# T-D04 历史独立技术复核记录

本文件保留2026-11-15原始技术复核范围；2026-11-16后续修改与专项委托结项另见[本轮review](review-closeout.md)，本文件不代替新版源码复核。

2026-11-15，Asia/Shanghai。真实非作者 AI `b04_audit` 只读复核，不参与 D04 实现；不是人类 D 签署、GitHub Approve 或 A 验收决定。人的独立决定 **pending**。

## B04 基础决定

基线 `ef56f016d5b703853f68bc083c337d14c36f767b`。独立审查准入、生命周期、报告校验、专用运行时与重启恢复。实际运行118项本地单元/替身与 `manage.py check --require-resolved-image` PASS；独立复算旧共机原始报告，仅作为历史核对。27项运行字节与 B04 历史部署摘要一致，README 文档变化不当运行变化。

技术决定 APPROVED，允许按现役摘要、平台健康和余量预检后复跑固定无害基础。不是新的真实远端运行结果。主任务另完成本轮 B04 五场景与受控重启实测。

## 新增观察器审查与修复

首审 CHANGES_REQUESTED：原代码只读 cgroup v2；Token 拒绝结果未进入最终判定；平台/残留结果未否决 PASS；清理异常可能阻止最后报告。四项已修复，之后多次受限执行前审查 APPROVED。

本轮 Token 权限的独立范围判断：可信控制面原生 Token 的 status/refs=201 必须保留，不能称最小权限通过；在既定 B05 无 Token 注入路径中，job 的有效权限由无凭据、无平台挂载/socket、断网及精确 bridge 准入共同证明。不能把201写成拒绝，不能推广到未来 Token 注入配置。旧 `all_denied=false` 与初次 FAIL 保留。

`job_probe.py` 只允许四个 IP TCP连接，无 DNS、元数据 HTTP 或凭据内容读取；容器内额外 `sleep20` 由可信控制面创建，用 host PID+starttime 验证 PID命名空间回收，不冒称 sample Python 的父子关系。5秒作业预算未动。

新增普通 bridge 仅承载可信临时 Gitea，恢复 B05 原测试网络语义；报告 `internal:false`。job 专用 daemon 与 `network=none` 未改变。资源随机名、双标签、精确ID与空endpoint清理，已知 docker0 缺陷仍强制总体 FAIL；不是修复平台网络。

`NoSyntheticCancel` 仅拦截旧测试 `run_candidate` 手动事件，允许未来原生适配器置位；真实 bridge 报告先于 finally 产生，未发现以 finally 伪造取消联动。

最后执行前 AST PASS，独立核对字节：

| 文件 | SHA256 |
| --- | --- |
| `job_probe.py` | `ebc7c61bf2efb255b24309123436882375a0ee5de41de0b48d215e736ef44a4c` |
| `real_suite.py` | `404f9d35a446bd4c9015c9e8b7d04cf7f827f8d9e27e6772c948c0c01e260cd9` |

决定仅为继续固定无害取证。最终源码/原始材料技术复核另记；新增提交导致摘要变化后需重新核对。人的意见未取得，不预填 approved。

## 已授权B2修复的独立源码复核

非作者AI b04_audit实际运行38项D04修复回归与86项现行B05回归，均PASS；在ef56f01临时副本应用补丁后，两文件与当前字节完全一致。B2源码技术决定APPROVED：仅异常Runner、精确可信绑定、clean/residue=false/deny时进入状态回收，普通取消先行等待，已完成run不写，原执行与清理结果不改。

- actions_demo.py SHA256：`0a82364457831aef8368fc57c8a0ab42cb266a0fd8f2273faca313d2fde76730`
- actions_suite.py SHA256：`60107be9ffe62b2ddb3edb236bc9fa373a9ddc8000dce95b38438a6ff78a0e6d`

最终harness已去掉旧partial discovery，直接使用新Fixture.close，避免以赋ID绕过未记录容器的created/Running=false检查。Source commit为fafd871563811d69ecac7f7b11d7358437cd9af1。此记录不宣称评审者已远端复跑，最终真实材料复核及人的决定仍pending。
