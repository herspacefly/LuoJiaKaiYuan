# T-B08 证据索引

本目录记录 T-B08 单服务器固定无害演示的当次证据。实现和操作边界见 [`infra/platform/receive-protection.md`](../../../../infra/platform/receive-protection.md)。

当前阶段：本地实现与逻辑测试已完成，真实服务器演练、待审提交绑定和独立评审尚未写入；缺失项目保持 `NOT_RUN`，不得用前序任务历史 PASS 代替。

计划证据：

- `unit-tests.txt`：B08 admission/hook 同步逻辑测试。
- `fixture.json`：固定对象 pack 的 case/OID/摘要；不含凭据。
- `real-results.json`：实际 Gitea、D08/B04、入口、SC-01–09 分项与清理结果。
- `verification.json`：源码 SHA、命令、结果和证据摘要汇总。
- `review.md`：非作者独立技术评审；作者不能自行补签。

真实结果生成前，不创建内容伪绿的占位 JSON。
