# T-A04 阻塞和待验收

- 本地设计/静态工作：无外部阻塞。
- accept：本轮模板尚未合入各目标默认分支，远程 UI 为 NOT_RUN。GitHub 由独立评审后授权合并者处理 PR，B/D 按[证据步骤](../../../acceptance/evidence/T-A04/README.md)核对三类 Issue 与 PR 新版预填并留证；不能由作者自合。
- accept：B 核对平台路径、D 核对内容和本地证据，非作者评审尚未取得记录。对最终 source_commit 记录 reviewer、决定、日期及 URL/路径后才能判断验收；作者 AI 不冒签。
- remote：Gitea 实例/精确版本/默认分支/登录名及仓库权限未知。B 提供测试对象，各成员核验账号；A 再准备真实 Gitea CODEOWNERS。现可继续使用成对模板、Schema、账号空值与规则路径设计。
- remote：GitHub 当前 protected=false，规则集 HTTP 403 提示套餐限制；保护、标签/里程碑等管理配置未获本轮授权且未执行。A/B 按 workflow 草案核对可用能力及纯文档直推与全 PR 保护的冲突，需变更时申请具体管理动作；不自动付费、改可见性或权限。不阻塞本地草案和本任务分支/PR 交付。
