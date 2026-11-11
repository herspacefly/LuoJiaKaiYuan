# 扫描执行边界（T-B04 契约）

`isolation-profile.json` 只把后续扫描器约束到 T-B04 专用节点与一次性执行环境，不实现或启动扫描。D05/D08 仍需定义工具摘要、只读快照、报告 Schema、最小写回身份和必要出口，并由 D 评审；仓库内脚本、依赖安装 hook、递归 submodule 网络操作都不得执行。

当前 `status` 明确为 `contract_only_not_executable`。B04 受审探针已在专用测试 ECS 留下动态 PASS 证据，但 D 独立复核仍待执行；扫描器不得因此上线。普通 Compose 网络、测试替身、本地静态检查或 B04 的固定探针均不能代替后续扫描器专项隔离验收。
