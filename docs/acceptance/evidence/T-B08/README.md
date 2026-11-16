# T-B08 证据索引

本目录记录 T-B08 单服务器固定无害演示的当次证据。实现和操作边界见 [`infra/platform/receive-protection.md`](../../../../infra/platform/receive-protection.md)。

当前阶段：源码 `71cccbe` 的本地回归与第十六次真实服务器演练已完成；待审分支正在发布，非作者独立评审保持 `NOT_RUN`。结论只限单服务器、固定无害对象、实际启用入口和明确关闭的 PR/merge 入口。

证据：

- `unit-tests.txt`：B08 admission/hook 同步逻辑测试。
- `fixture.json`：固定对象 pack 的 case/OID/摘要；不含凭据。
- `real-results.json`：实际 Gitea、D08/B04、入口、SC-01–09 分项与清理结果。
- `verification.json`：源码 SHA、命令、结果和证据摘要汇总。
- `review.md`：非作者独立技术评审；作者不能自行补签。

最终 `real-results.json` SHA-256 为 `bd9e3548477829741dbd9a8c45ffc6252205544c6a7216f24bdceea0ea39d866`。其中 `different_version_upgrade=NOT_RUN_KEEP_WRITES_CLOSED`，不得写成跨版本升级通过。
