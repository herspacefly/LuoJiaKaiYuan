# T-B08 进度

- 目标：单服务器固定无害演示的全局接收与引用保护；不扩成生产或任意输入。
- 顺序：前置/扩展点核对 → 薄 hook 与 admission → D08/B04 固定扫描绑定 → 本地测试 → 真实入口/故障/维护演练 → 独立评审。
- 已完成：A05/C07/D08/B03/B04 交接核对；独立任务分支；策略、双 hook、同步器、控制器、固定 pack、逻辑测试及真实演练驱动。
- 本地结果：10 个 B08 单元测试通过；Python 编译、shell 语法、pack/OID/index-pack 与差异检查通过。
- 第一次真实演练：绑定 `8b3c574`；上传物和 D08 摘要一致，在平台隔离自检因 Docker 将 tmpfs 放在 `HostConfig.Tmpfs` 而非预期的 `Mounts` 结构失败；未进入账号/仓库/扫描，清理 PASS、现役平台健康。证据见 `real-first-run.json`。
- 第二次真实演练：绑定 `cf3438d`；隔离、固定对象、22仓库registry、admission Unix socket和全库双hook清单均 PASS，准备 SSH known_hosts 时使用了非默认 host-key 路径而失败；未发生 receive/扫描，清理 PASS。证据见 `real-second-run.json`。
- 第三次真实演练：绑定 `0412e8a`；SSH client/account/known-host 准备 PASS，HTTP 首写经真实 D08 扫描后发布精确 main；SSH push 失败且 refs 未变，全部临时资源清理 PASS。证据见 `real-third-run.json`。
- 第四次真实演练：绑定 `c085517`；HTTP 再次 PASS，SSH 退出128且仅 `ssh_missing=true`，确认镜像无SSH client；其他认证/host-key/连接/hook类别均 false，清理 PASS。脱敏证据见 `ssh-diagnostic.json`。
- 第五次真实演练：绑定 `0cbe57c`；HTTP/SSH/原生负例首写，历史/重命名/tag/跨ref/多ref/增量密钥，ignore、规则缺失、超时、对象限额和工具故障均 PASS；默认分支删除被Gitea原生拒绝，harness误要求删除成功而停止，清理 PASS。摘要见 `real-fifth-progress.json`。
- 第六次真实演练：绑定 `5a336ea`；默认分支删除拒绝及 `=100MiB`、`>100MiB`、tip删除后仍可达、多ref大小场景 PASS；随后仓库级fsck断言发现app.ini配置未持久化而停止，清理 PASS。摘要见 `real-sixth-progress.json`。
- 正在进行：由全库同步器显式写入并验证三项Git接收完整性配置，使新库、恢复和重同步对账均可独立证明。
- 风险：D08 仅支持固定 case；未知输入必须拒绝。C07 不提供完整最终 ref 原子授权，不能由 B08 冒称补齐。
- 下一步：真实演练、修复、全量回归、敏感信息检查、推分支/PR、非作者评审。
