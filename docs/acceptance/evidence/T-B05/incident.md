# T-B05 实施中的失败与修复

所有中间结果保留为历史，不替代最终源码复验；没有删除/跳过测试或降低准入。

- 本机/服务器既有 Python 不包含 pip/ensurepip：本地使用现有 uv 创建被忽略 venv；服务器使用独立无 pip venv，摘要锁定的 PyYAML wheel 经受审安装器离线解包，不修改共享 Python。
- 初始镜像构建失败：BuildKit 把本地 sha256 内容 ID 解释成远端库名；日志确认后沿用 B04 已验证 DOCKER_BUILDKIT=0。第二个独立问题是 B04 .dockerignore 排除了新样例；改为临时两文件 build context，未放宽旧 allowlist。初次失败在生成报告之前，不能把缺失文件当成功。
- 原生 API 兼容：Gitea 28.3.0 注册 Token 路由实际为 POST；先前 GET 返回404。源代码核对后修正，其他 API 未开放到原平台。
- 原生凭据语义：Gitea 自动注入 GITHUB_TOKEN/GITEA_TOKEN；仅允许两个值均等于服务端当前 task token，且仅进入可信控制面。旧身份复验实际返回 HTTP500/unknown 加精确 unregistered runner 文本，不能把普通500视为撤销。
- 非 root 路径检查：Python3.12 Path.exists('/root/.ssh') 抛 PermissionError，样例因此 exit2；采用 B04 的不可见路径语义，lstat 对 EACCES/EPERM/不存在判不可见，其他 I/O 错误仍失败，补回归后重建镜像。
- 取消时序：原生取消先终止桥接客户端；控制器仍需独立完成日志与销毁。固定样例输出就绪报告后再取消，并等待持久报告。故障收尾另外关闭准入、计数并排空已入场调用，防止延后 handler 在主进程退出时留下作业。
- 独立复核要求对所有模式检查隔离报告，对原生 head/event/conclusion/log 做断言；失败/超时不再只看退出码。真实清理故障的 residue='unknown' 映射为 failed/null，保留执行成功和最终 deny。
- Workbench 文件传输后旧 session 的输出边界异常：命令超时或无完整输出均未记PASS；另建 Workbench 会话并明确 session-id、顺序执行，不切 SSH、不重启平台。

历史第07轮已跑通6项执行与2项真实准入反例，但其源码早于最终收尾/有界请求修复，仅保留对照；最终依据 real-results.json 及 server-after.json。
