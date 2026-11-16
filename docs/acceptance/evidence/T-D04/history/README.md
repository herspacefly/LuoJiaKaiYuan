# 历史故障与维护原件

本目录只用于追溯失败及网络对象归属，不代填 PR29 当前源码的 PASS。当前验收入口为[上级 README](../README.md)；精简后的[派生索引](../collection.json)在 `historical_records` 中保存保留文件的原始大小、SHA256 和服务器来源，结果/时间未改写。

| 保留范围 | 必须保留的原因 |
| --- | --- |
| [缺镜像锁失败](local-95b36ad/missing-images-lock/real-results.json)及同目录四份原件 | 旧导出缺少依赖，真实退出失败；该目录不包含旧版本的整套成功快照 |
| [旧取消判据审计 FAIL](local-b7d93cb/static-report.json)及对应[真实结果](local-b7d93cb/real-results.json)、[执行](local-b7d93cb/execution.json)、环境、[源码清单](local-b7d93cb/deploy-manifest.json)、B04实测 | 原生取消成功但旧判据仍要求拦截手动信号，不能将其 FAIL 改写为 PASS；重复源码清单只保留一份 |
| [首次安装 FAIL](runtime-operations/runtime-fix-20261116/failed-install-result.json)、部分桥归属、离线来源与[精确救援](runtime-operations/runtime-fix-20261116/partial-rescue.json) | 证明仅处理有明确归属的对象，没有把未知网络当作清理对象 |
| [成功安装](runtime-operations/runtime-fix-20261116-attempt2/install-result.json)、[平台桥恢复](runtime-operations/runtime-fix-20261116-attempt2/platform-bridge.json)与前后正控/空闲观察 | 保留真实变更对象、源码/配置、地址/路由影响、快照和回滚；外层校验 FAIL 与子项 PASS 分开 |

两份 `runtime_install.py` 是对应事故的原始操作证据，不是现役通用安装入口。现役维护及回滚见[运行时维护](../../../../../infra/runner/runtime-network.md)和[当前 source rollback](../session-followup/commands/rollback-source.py)；服务器上的归属回执和恢复备份未清理。

已入库的 #26/#27 原件使用[默认基线 e2c6638](https://github.com/herspacefly/LuoJiaKaiYuan/tree/e2c6638b1c18000eab5a8b88f92f55b82ee438c3/docs/acceptance/evidence/T-D04)。不再使用的旧成功快照、一次性初装/续接及传输脚本、中间路径/解释器/导出标签诊断已从 PR29 当前树移除；如需审计此次整理前的状态，可查[原公开提交 25cae5f](https://github.com/herspacefly/LuoJiaKaiYuan/tree/25cae5fee06989257ee1a77340759ba6979e2fc3/docs/acceptance/evidence/T-D04)。未改写原始导出收据；新的精选文件列表明确标为派生。
