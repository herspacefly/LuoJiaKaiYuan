# T-B05 非作者技术复核

评审者：本会话独立子代理 `final_audit`，没有参与这些实现文件的编写。结论 **APPROVED**；源码 `78068bc6e74f6305e04330055302fc5534b83478`，限定同机固定受审无害演示。此记录不是人类 D 签署、GitHub Approve、核心正式采用确认或自合并许可。

## 源码与验证

独立读取准入策略、RPC wire 解析/代理、桥接、样例和编排，并核对源码提交。固定 host bridge 必须通过完整 payload 结构、固定命令、仓库/事件/来源/精确提交匹配；样例由 B04 新容器执行，断网、无挂载、无 Token、非 root；没有发现任意仓库命令能够越过该过滤。核对本地完整测试日志为204项/OK。

复核曾指出并确认修复：原生 SHA/结论/日志必须断言；故意失败与超时也必须验证全部隔离材料；桥接需随机身份；取消时客户端先退出不能截断生命周期；关闭准入和 active_calls 计数必须原子，延后 handler 不得绕过排空；请求行、头和 body 需超时/连接上限；镜像锁及真实版本需补证。相应回归和最终源码均已核对，无剩余 must-fix。

## 最终真实材料独立复核

评审者在本地独立运行校核脚本，逐个 `git show` 重算13个运行文件摘要，均等于 `real-results.json` 的 tool_lock 与 `server-after.json`；镜像锁原文件摘要也匹配源码提交。未以第07轮历史 PASS 代替最终字节复验。

- 最终报告 SHA256：`e66b70ba8cbdb677732046860659081e597c1a9f9b316e0fcd1453767a7b7e90`。
- 事后核对 SHA256：`06d7a6268dab83c7a077b37a5f2796ed3bd572d7b7dbb532dce6011e87aa2b91`。
- 6个独立环境，成功/故意失败/超时/取消/清理失败/PR成功均符合预期；每例原生 run/job 的 SHA、event、run ID 一致，全部样例日志通过身份/工作区/无凭据路径校核。
- 6例原生日志包含精确 head。取消例原生日志不含 environment ID，因为桥接客户端已被取消；可信控制面报告独立保留完整 environment 和 cleanup，不冒称取消后客户端还回传了销毁结果。
- 两个原生 job 同时 queued；6个 Runner 启动前 offline。2个真实未知 SHA/workflow 篡改任务执行前拒绝，容器创建0；8个旧 Runner 身份均得到明确服务端拒绝。
- 清理故障保留 execution=succeeded、cleanup=failed、native=failure、policy=deny；暂停后的新作业 REFUSED，随后精确回收实际保留容器。
- 事后专用容器/卷及临时 Gitea 容器均0，3个专用单元 active，B04 未 pause，原平台三个容器 ID 与 B04 存档相同且 healthy。

本复核没有另行操作服务器；结论来自原始材料与源码字节的独立校核。四类扫描和模型仍 NOT_RUN，可信 `luojia/ci` 未签发。完整 AC-CI/D04/C08、生产和任意未知代码安全不在本批准内；任务 PR 领域评审及合并仍按 workflow 处理。
