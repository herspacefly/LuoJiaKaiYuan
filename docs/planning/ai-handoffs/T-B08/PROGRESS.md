# T-B08 进度

- 目标：单服务器固定无害演示的全局接收与引用保护；不扩成生产或任意输入。
- 顺序：前置/扩展点核对 → 薄 hook 与 admission → D08/B04 固定扫描绑定 → 本地测试 → 真实入口/故障/维护演练 → 独立评审。
- 已完成：A05/C07/D08/B03/B04 交接核对；独立任务分支；策略、双 hook、同步器、控制器、固定 pack、逻辑测试及真实演练驱动。
- 本地结果：13 个 B08 单元测试通过；`infra/platform` 127/127、`infra/scanner` 33/33（`TMPDIR=/private/tmp`，避免 macOS `/var` 符号链接）、`services/scanner` 42/42；Python 编译、shell 语法、JSON 与差异检查通过。
- 第一次真实演练：绑定 `8b3c574`；上传物和 D08 摘要一致，在平台隔离自检因 Docker 将 tmpfs 放在 `HostConfig.Tmpfs` 而非预期的 `Mounts` 结构失败；未进入账号/仓库/扫描，清理 PASS、现役平台健康。证据见 `real-first-run.json`。
- 第二次真实演练：绑定 `cf3438d`；隔离、固定对象、22仓库registry、admission Unix socket和全库双hook清单均 PASS，准备 SSH known_hosts 时使用了非默认 host-key 路径而失败；未发生 receive/扫描，清理 PASS。证据见 `real-second-run.json`。
- 第三次真实演练：绑定 `0412e8a`；SSH client/account/known-host 准备 PASS，HTTP 首写经真实 D08 扫描后发布精确 main；SSH push 失败且 refs 未变，全部临时资源清理 PASS。证据见 `real-third-run.json`。
- 第四次真实演练：绑定 `c085517`；HTTP 再次 PASS，SSH 退出128且仅 `ssh_missing=true`，确认镜像无SSH client；其他认证/host-key/连接/hook类别均 false，清理 PASS。脱敏证据见 `ssh-diagnostic.json`。
- 第五次真实演练：绑定 `0cbe57c`；HTTP/SSH/原生负例首写，历史/重命名/tag/跨ref/多ref/增量密钥，ignore、规则缺失、超时、对象限额和工具故障均 PASS；默认分支删除被Gitea原生拒绝，harness误要求删除成功而停止，清理 PASS。摘要见 `real-fifth-progress.json`。
- 第六次真实演练：绑定 `5a336ea`；默认分支删除拒绝及 `=100MiB`、`>100MiB`、tip删除后仍可达、多ref大小场景 PASS；随后仓库级fsck断言发现app.ini配置未持久化而停止，清理 PASS。摘要见 `real-sixth-progress.json`。
- 第七至十四次真实演练：依次修复仓库级完整性配置持久化、Gitea 28.3 Web 表单契约和 API 场景初始化；真实发现内部 PR merge 不走 receive hook，且 branch protection、`has_pull_requests=false`、`archived=true` 均未阻止管理员 merge 更新 ref。每次失败均 refs/资源清理或专用临时环境销毁 PASS，未修改现役平台。
- 第十五次真实演练：禁用 `repo.pulls` 后 40 项检查与清理 PASS；收尾核对发现策略仍把 merge 标为 enabled，因此该报告只作中间结果，不作为最终证据。
- 第十六次最终演练：绑定源码 `71cccbe`；策略将 merge 明确列为 kept closed。40 项真实检查 PASS、cleanup PASS，PR 创建/merge API 均 404 且 refs 不变；原平台三容器保持健康。最终报告为 `real-results.json`，SHA-256 `bd9e3548477829741dbd9a8c45ffc6252205544c6a7216f24bdceea0ea39d866`。
- 敏感凭据形状检查：T-B08 源码、说明、交接与证据命中 0。
- 风险：D08 仅支持固定 case；未知输入必须拒绝。C07 不提供完整最终 ref 原子授权，Gitea 内部 merge 在本轮保持关闭，不能由 B08 冒称补齐。
- 已发布：任务分支 `codex/T-B08-qwqwq397-global-receive-protection` 已普通推送，且用 merge 同步默认基线 `2c8767171975cd207079c7cb3ce4df886272c4d9` 后 127 项回归复验通过。
- 下一步：连接可用的 GitHub 客户端后创建 Draft PR；再由非作者完成独立技术评审。当前环境无 `gh`、可用浏览器或已连接 GitHub 插件，因此未伪造 PR URL。
