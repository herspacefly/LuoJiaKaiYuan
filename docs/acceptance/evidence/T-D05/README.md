# T-D05 候选交付与证据

当前实现中，未验收。仅单服务器、固定受审D03无害输入；不开放任意上传或签发合并许可。源码/服务协议见[SUPPLY](../../../../services/scanner/SUPPLY.md)，三个层级及评审状态见[交接](../../../planning/ai-handoffs/T-D05/handoff.json)。

已完成：锁文件/来源/依赖关系、base/head/candidate差异、独立双情报/投影/完整分页/CVSS/时效、七规则Semgrep进程边界、报告语义验真与C04候选适配。本地测试为可信合成输入、明确进程/运行时/Proof替身，不能证明真实Semgrep/容器/ACL。

- [前置来源](dependencies.json)：A05/D01/C01及D03/B04/C04实际SHA和受限范围。
- [glibc工具闭包](tool-wheels.json)、[musl工具闭包](tool-wheels-musl.json)：官方PyPI 68个精确wheel的SHA256/许可元数据；不是输入仓库依赖。
- 真实容器、SAST正负、SCA合成匹配及C04持久任务/ACL：尚未运行，NOT_RUN；准备完成后逐项记录，不复用历史PASS。
- profile冻结/原创规则分发许可、B/C领域及非作者独立评审：pending；作者不签他人批准。
