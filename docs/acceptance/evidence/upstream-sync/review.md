# PR #48 技术审查与修复

审查对象：`herspacefly/LuoJiaKaiYuan` PR #48，输入 head `31af88f`，基线 `b1fda16`。审查日期 2026-11-28。范围为该 PR 的前端、API、队列、Git Worker、凭据与失败路径、代理接线、依赖和证据；本次是作者侧 AI 技术复核，不冒充非作者人工批准。

结论：本轮发现的三类 P2 问题已用失败用例复现、修复并回归。当前文件版本见 [source-manifest.json](source-manifest.json)。本地可复现检查通过；远程 CI 和正式批准以 PR 最新 head 的实际记录为准。没有生产部署、合并或放宽保护。

| 问题 | 影响与根因 | 修复及验证 |
| --- | --- | --- |
| P2：浏览器存储异常阻断同步/重试 | sessionStorage getter 在监听器注册前抛异常；存入数字、数组、坏 ID/请求键会陷入错误；removeItem 失败后反复读取旧终态任务 | getter/读写失败降级内存，验证恢复记录结构，仅保留任务 ID/请求键；三个新增 UI 用例先失败后通过；资产版本升到 v2 |
| P2：异常 PAT 先入队后失败 | 上游 Token 校验遗漏 DEL、非 ASCII 和 lone surrogate；可在加密后才因 OS 环境编码失败 | 支持的 PAT 限定可打印 ASCII、长度最多4096，入队前返回 BAD_REQUEST/400，检查未生成任何任务 |
| P2：Gitea 异常 JSON 导致 500/错误分类 | HTTP200 不代表用户/权限结构有效，直接对 null/list/permissions:null 调用 get，bool ID 被当整数比较 | 校验身份和仓库响应形状、严格整数 ID 与布尔 push，异常安全映射 GITEA_UNAVAILABLE/503，正常撤权仍 NOT_FOUND；两个新增后端用例覆盖 |

[review-red.json](review-red.json) 记录修复前的失败结果，原始调试日志保存在忽略的 `.local`。本轮实测：后端22项、UI11项、HTTPS API→队列→Worker→真实Gitea13项、Chromium与平台结果7+5项均通过；语法、pip check、diff --check通过。共享导入夹具未改，初始实现的14/17项证据明确保留原范围；两个远端工作流应在最新提交上再次运行。

安全复核：任务只对当前有写权限者入队/查询，执行和push前复验；目标从平台元数据构建，源走运维白名单；平台/上游PAT分离ASKPASS，队列加密、终态清除，前端不存Token；持久事务claim、repo活动唯一索引及精确OID lease防止重复消费/丢并发提交；冲突abort不push；超时杀进程组并清理专用目录。不执行源代码或子模块，不挂平台数据与Docker socket，不关闭原生门禁。硬中断或存储故障的保守状态和恢复限制已在服务README说明。

补充扫描见 [security-review.json](security-review.json)：Bandit1.9.4扫描生产Python，无跳过、无报告；pip-audit2.10.1核对11个锁定包，无跳过、无已知漏洞；npm audit核对开发测试依赖，无已知漏洞。它们不构成完整漏洞证明、secret全扫描或生产可信门禁。

合并条件区分：

- 代码、相关回归、文档和精确提交CI都通过后，本轮技术问题可关闭；单凭GitHub的mergeable=true不能代替评审。
- 现场只读查询显示默认分支protected=false，输入head无review/讨论线程；本次未调整仓库保护。按 [项目工作流](../../../governance/workflow.md#pr-准入与独立评审) 的“至少一名非作者评审”，以及身份/隔离/持久化的领域复核，仍需真实评审记录。作者不预填Approved，AI不自批自合。
- 尚未执行现役部署、真实GitHub/GitLab/Codeberg私源PAT/SSO与生产门禁验收。它们属于发布/业务验收条件；本PR交付代码及隔离集成，不以合并替代这些验收。

完成正式评审的对象为PR #48最终head：有权非作者成员检查Files changed、本报告和Actions，确认无未解决问题后提交Review changes → Approve。被授权合并者再核对同一head检查结果并处理合并；本次没有替人提交该决定。
