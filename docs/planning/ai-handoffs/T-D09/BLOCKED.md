# T-D09 阻塞

- **B / qwqwq397：可信控制通道。** Workbench连续三次返回退出码0而stdout为空，随后原件下载超时；只读SSH备用因主机密钥变更校验拒绝，未关闭校验/删known_hosts。B从可信ECS/Workbench控制台核对实例身份及通道，详见证据CONTINUE.md和remote-observability.json。不是“系统盘没空间”，原256MiB空间阻塞已解除。
- **D09接续AI：真实原件与必要修复。** 24e95c4有界执行器已提交，PID回执2912058，控制目录/tmp/luojia-d09-real-24e95c4；最终状态未取回。先查看已有任务/执行池，不能重复启动。核对两个真实门禁、当前PG组件与moderation及全部清理；缺失或失败继续修复并按最新源码重跑。ce8e483/f28171e/af44b16旧FAIL和历史NOT_RUN不可覆盖。
- **C / PYbCu（A协调）：最终SHA独立评审。** 当前最终实测未齐，尚未请求最终候选评审，无实际批准。待接续AI补全原件后实际请求非作者审C08身份与夹具最小修复、D09、真实门禁及限制。作者不代签。

已独立完成：24e95c4本地239项PASS、代码/配置逐文件核对、官方情报刷新和登记复核、空间解除与自己构建层清理。没有成员补代码事项；原分支/PR保持Draft，未Done。精确命令和未取回对象见docs/acceptance/evidence/T-D09/CONTINUE.md。
