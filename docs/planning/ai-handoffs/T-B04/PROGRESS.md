# T-B04 执行与交付记录

1. 目标：单服务器平台与专用执行运行时共机，仅固定受审无害探针，逐作业新环境并销毁。
2. 沿用 PR #18，原 head `48dcb2d3c7b0f88ea70aa8ef48ff1670fae06f85`；PR #16 旧 KVM 路线由新版替代。
3. 当前受验运行代码 `05d7d015f3307299c56012d62d7e90a59d069310`，集成输入 `b300773bcb867890235962c9e15748daa0c4bd63`。
4. A05/B02 已完成真实交接且包含于基线；本轮另有自主合并与精确清理授权。
5. 顺序：准入/生命周期 → 共机部署 → 固定探针/限额 → 受控自动回收 → 非作者复核 → 授权合并清理。
6. 写入 B04 基础设施/证据/交接及必要公共事实说明；未启动 B05、扫描器或上传代码。
7. 风险边界：容器共享内核，仅受审固定输入；必需证据缺失/漂移/失败/清理未知均拒绝。
8. 实现/本轮联调/本轮验收均 ready；人类 D 未签署，以真实非作者 AI 复核和专项授权结项，不冒签。

## 实际验证

| 类型 | 命令或操作 | 结果 |
| --- | --- | --- |
| 服务内 | `python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v` | 118 项 PASS，单元/可信 subprocess 替身 |
| 静态 | `manage.py check --require-resolved-image`、`py_compile` | PASS |
| 部署 | `setup_runtime.py`、28 文件 SHA/权限、两个 daemon/containerd 地址与 namespace、2 GiB loop 和四单元 | PASS |
| 共机 | `demo.py suite` | 两轮网络/挂载/身份、资源超限、超时、取消均通过；5 个独立环境全 clean，平台健康 |
| 自动回收 | `restart_probe.py` | 杀控制器留下 1 个孤儿，重启仅专用 Docker 后自动 unit 成功并回收；剩余 0 |
| 失败关闭 | `collect_final.py` 六类准入反例 | 创建前拒绝；每类 Docker 调用 0 |
| 独立复核 | 两位非作者 AI 分开核验运行代码/准入/原始材料 | APPROVED，不冒充人类 D 或远端重跑 |

完整原始材料见 [shared-demo](../../../acceptance/evidence/T-B04/shared-demo/README.md)。历史初次 suite、失败日志和中间平台控制接口恢复如实保留；修复原因见 incident，不以旧 PASS 代替最终结果。源码 SHA 不要求包含其后文档/封存记录自身。

## 当前交付状态

B04 本轮受限范围 Done；PR #18 已合入 `80970084118130150f50580d9293869d29450960`，PR #16 已以被新版替代关闭。两条远程 B04 分支、本地任务分支/四条任务 tracking ref、旧服务器 runner 及八个旧部署目录和本轮临时文件均已按清单清理；旧服务器目录先归档校验。当前代码/正式证据/恢复归档、平台卷/凭据与专用运行时保留，清理后平台仍健康、任务容器为 0，见 [closeout](../../../acceptance/evidence/T-B04/shared-demo/closeout.json)。

B05、扫描、模型、生产开放和任意上传代码安全分别属于后续任务，本次没有运行；它们不列为 B04 的未完成事项。
