# T-B07 可复现部署与维护证据

日期：2026-11-18（Asia/Shanghai）。范围限定为指定单服务器、当前已审镜像锁和固定无害样例；不扩大为生产、任意上传代码或不同版本升级通过。

服务器最终复验绑定源码提交 `4dfec16d92d1bc297d760279d60a2f9163325dea`。`server-inspect.json` 与 `server-rehearsal.json` 保存 B07 操作清单、预检器和演练器的 SHA-256，均与该提交逐项一致。

## 结论

- 本地实现与依赖契约检查通过：16 项单元测试，A05/B02/B05/B06/B08 五份交接就绪，B06 十个验收绑定文件摘要一致。
- 服务器干净首次安装、镜像拉取、三服务启动、CA/健康/状态、脱敏日志、stop/up 持久性和精确清理通过；临时项目五个卷删除，容器/网络残留为零，现役平台恢复健康。
- B05 六个固定场景和两个执行前准入反例通过；一次性 Runner 身份均由服务器拒绝再次使用，故意清理失败正确产生 `policy_status=deny`。
- B06 九组一致备份、空白恢复、数据/登录/clone/ACL、真实 D08、B08/SC-09 和重启持久性通过；最终干净报告的 RPO 6.344 秒、RTO 128.283 秒，秘密工作区和临时项目清理通过。
- Runner `pause/recover` 返回暂停成功、无残留、恢复列表为空。

技术结论为 `PASS_RESTRICTED_SINGLE_SERVER_CURRENT_IMAGE_LOCK`。不同版本升级没有可用的已审新镜像摘要，保持 `NOT_RUN_NO_REVIEWED_NEW_DIGEST_KEEP_WRITES_CLOSED`；另一成员独立演练和非作者批准也为 `NOT_RUN`。因此本轮可以提交评审，但不能把 `acceptance_ready` 标为 true 或把任务标记 Done。

## 报告

- [本地检查](local-checks.json)
- [服务器只读盘点](server-inspect.json)
- [精确项目日志摘要](server-logs.json)
- [干净安装与维护演练](server-rehearsal.json)
- [B05 固定 Actions 场景脱敏摘要](server-actions.json)
- [B06 空白恢复与 B08/SC-09](server-recovery-clean.json)

原始 B05 报告含运行时私有身份，只保存在服务器 `/opt/luojia/b05-demo/.local/b07-acceptance-20261118/`，未进入仓库。备份秘密包、密钥和临时凭据均未下载或作为附件。

## 失败历史与修复

1. 服务器没有全局 Python 3.12，系统 Python 3.6 又不支持 B02 的 `subprocess.run(text=...)`。最终复用 B05 已审 venv 的底层 UID1000 Python 3.12，不修改私有目录权限。
2. 初版降权进程继承 `/root` 工作目录，Compose 因无权 `stat .` 拒绝。演练器改为在精确平台目录运行，并增加回归测试。
3. 首次维护演练所有部署检查通过，但成功清理后 `finally` 二次清理误报卷集合为空。清理改为正常路径要求完整五卷、失败路径允许已清空的幂等状态；第二次演练通过。
4. macOS tar 带入 AppleDouble 文件，第一次 B06 复验先因受信文件所有者拒绝，后续成功报告又包含多余摘要。服务器任务源码改为 root 所有并删除全部 `._*` 后重新复验；仓库仅保留最终干净报告。

所有失败均保留非零状态，没有放宽阈值、跳过检查或改写为成功。每轮临时对象清理和现役平台保持情况都实际核对。
