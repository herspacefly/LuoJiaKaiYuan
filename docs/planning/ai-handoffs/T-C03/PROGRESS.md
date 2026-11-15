# T-C03 进度

1. 目标：单服务器受限演示的Gitea OAuth2、服务端会话、CSRF、ACL和撤权。
2. 范围：C03服务、接口、证据、交接及对应现状入口；不实现C04/C08。
3. 前置：A05/C01/C02/C07的已合并交接已核实，source SHA与Squash合并SHA分别记录。
4. 原PR #23的head为caf4d70；本次在同分支评审和修复，未重写历史。
5. 负责人明确授权本次评审、修复、合并及精确清理，见user-authorization.md。

## 实现与评审

原作者使用Flask/Authlib S256 PKCE、SQLAlchemy原子state、Flask-Session/CacheLib、Fernet和独立集成库。原39项检查与ECS50项检查已完成，历史报告保留。当前评审发现非ASCII比较500、readiness假就绪、OAuth故障误报401等，先加入5项回归获得10个失败断言，再修复并扩大为44项PASS；另44项C02回归PASS。

公开基线更新时正常merge同步B05已合并提交2b974e8；C03被测源码为 `d9b64a89021c082f5f07b4ac2766a711608ae017`。本地Docker Desktop内部桥接数据库不可达，失败已脱敏保留、临时资源销毁；改用Workbench在ECS独立临时实例取得53项真实PASS，包含新增故障就绪/退出检查。Python/依赖和源码均为本轮临时目录，未改现有平台。

## 交付与收尾

- 实现、联调、验收就绪均true，status=done仅限本轮会话/ACL演示；评审由当前会话完成，修复亦由当前会话实施。按负责人专项授权合并，不伪造B/D或另一修复评审者。
- 本次服务器临时项目容器/网络/卷为空，源码/依赖/凭据目录精确删除，原B02三容器仍健康，见server-cleanup.json。
- 原任务提交及本次真实被测源码保存为可恢复bundle，Squash后新clone检查不依赖远程PR分支仍存在。
- PR #23已Squash合入99be61d；原C03远程/本地分支、独立task worktree和本轮临时文件已精确删除，见closeout.json。正式测试与失败证据保留，其他任务现场未改动。
- C04使用逐对象当前ACL及CSRF，B在后续演示组装时部署专属用户/TLS/集成库；C07完整门禁NO_GO不变。
