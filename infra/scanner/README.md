# 扫描执行区接入边界（T-B04）

本任务的执行配置与受审基础探针共用 [runner 一次性 VM 配置](../runner/README.md)，没有第二套较弱的扫描容器路径。当前是 offline probe only：扫描器、仓库输入和网络均未启用，真实隔离与扫描均 NOT_RUN。

给 D08/D05 的对接输入是 `b04-offline-probe-v1`、固定 VM/systemd 资源边界、未来真实动态证据及 D 的基础复核记录；[T-B04 handoff](../../docs/planning/ai-handoffs/T-B04/handoff.json)目前不能作为“隔离已通过”的凭据。固定探针 ISO 是只读 NoCloud 输入，包含平台审查的探针源码和非秘密目标地址，不能直接换成用户仓库脚本。

后续扫描执行配置须由 B/D 对接：固定 SHA 的有界只读快照/规则/工具/情报分别锁摘要，以只读块设备或受审解包方式传入；不共享宿主目录/socket、不注入平台身份、不解析安装脚本、不递归 submodule 或联网下载依赖。结果经受限且有大小/类型校验的通道输出，不能把任意串口文本当可信扫描报告。资源超限、覆盖缺口、工具/情报失效都保持失败；改传输/出口/镜像需重跑基础隔离。

本轮没有修改 D 的 `services/scanner/` 或 `tests/`。具体待审方案见 [review-plan](../../docs/acceptance/evidence/T-B04/review-plan.md)；方案不是 D 已批准，也不是扫描实现入口。
