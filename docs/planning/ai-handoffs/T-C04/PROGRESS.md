# T-C04 进度

1. 目标：单服务器固定受审输入的持久事件、任务、租约和报告权限；不签发合并许可。
2. 基线ef56f01；A05/C01/C03已满足，复用已合并C03 PR#23及C02。
3. 源码2d75e353814558ee40f3b0d7e535b83fce02f333；本任务分支codex/T-C04-PYbCu-durable-tasks，Draft PR #25。
4. 已实现独立用户/HMAC/mTLS通道、原始验签、事务去重/outbox、租约/fence、重试/终态与取消通知。
5. 已实现权威refs/profile对账、固定输入下载、当前ACL/撤权、报告保留及控制器runtime绑定。
6. 本地54 PASS；C02/C03各44 PASS；临时真实PG/Gitea/HTTPS/mTLS 76 PASS，资源清理PASS。
7. B05/D08适配器本地已测；实际CI/扫描桥接及原生Webhook自动投递NOT_RUN，报告夹具不计实扫。
8. 开发可交付，集成/验收未齐；待B/D接口领域确认及非作者评审，不标Done，不自批自合。
