# T-A02 官方矩阵复核证据

日期：2026-11-01，Asia/Shanghai。操作者：A 角色 AI（协助 herspacefly）。类型：AC-DOC 的本任务子集，官方资料只读调查与本地静态检查。不是整个 AC-DOC 或产品运行验收；成员上手演练仍未运行；当前用户已明确确认文档任务可标 Done，见 [确认记录](user-confirmation.md)。输入基线 `63ea2c66621cae0f131e14a1b09225a162797bb7`，本轮被检查内容及提交关联见 [PROGRESS](../../../planning/ai-handoffs/T-A02/PROGRESS.md) 和 [handoff](../../../planning/ai-handoffs/T-A02/handoff.json)。

## 产物与边界

- [matrix-row.schema.json](matrix-row.schema.json) 定义九字段、ID/枚举/来源格式；[matrix-row.example.json](matrix-row.example.json) 是 REP-01 的真实文档示例，项目未部署。
- [original-ids.json](original-ids.json) 保存原基线 115 ID；[row-review.json](row-review.json) 为 123 行逐项依据判断，全部 runtime_result=NOT_RUN、独立评审 pending。
- [source-checks.json](source-checks.json) 记录 91 个官方来源的 URL、查阅日期、HTTP、重定向、标题、原始响应 SHA-256 和文档版本。摘要是内容指纹，不是正文归档，也不证明官方内容永久不变；GitHub/工具滚动文档未锁二进制。HTTP 200 仅是读取结果，语义结论看逐行复核。未存整页正文。
- [check_matrix.py](check_matrix.py) 离线核验九字段、原 ID、来源引用、证据日期/版本、示例、交接 Schema 和本任务相对文件链接；不判定网页语义真实或安全控制已实现。
- [collect_sources.py](collect_sources.py) 用 Python 标准库读取限定官方 HTTPS 文档；超时/访问失败如实记录，非 1.25 文档线不能当对应来源成功。不读取私有项目内容、不执行下载内容。

## 复现

从仓库根执行；Python 3.12.3 和环境已有 `jsonschema` 4.10.3 用于静态检查，本次未安装依赖。未将它们加入应用依赖或声称有业务测试套件。

```bash
python3 docs/acceptance/evidence/T-A02/check_matrix.py --self-test
git diff --check
git diff --cached --check
```

网络复查可选，会覆盖来源快照；本轮使用下列日期，日后必须换成实际查阅日期并同步文档/检查器快照日期，不沿用旧日期伪造新结果。提交前查看差异。

```bash
python3 docs/acceptance/evidence/T-A02/collect_sources.py --checked-on 2026-11-01
```

检查器退出 0 为该次静态检查 PASS，异常退出 1 为 FAIL；缺少现有 `jsonschema` 时启动失败也不算通过，不因本 W1 任务自动安装依赖。来源读取器有任何来源不可用则退出 1。`--self-test` 用内存中的可信数据故意制造重复/缺失/多余字段、非法 ID、来源、伪完成、漏评审、链接漂移、失败/过期来源和版本混用；预期全部拒绝，不修改仓库。它不代表真实用户越权测试。

## 结果与限制

实际静态报告见 [static-report.json](static-report.json)，包含被检查研究资料/脚本/Schema 的内容 SHA-256；提交前命令与退出码见 [verification.json](verification.json)。本轮九字段/原 ID/来源/版本/交接 Schema/相对文件链接检查 PASS，原 15 类故意失败反例及 3 类非法完成状态全部拒绝；读取器实际结果为 91 个 FETCHED、0 个不可用。检查不验证 Markdown 锚点、全部外站的下级链接或网页语义，也不是全仓库任务依赖/模板检查。

动态部署、Git push 接收、真实 Gitea API、隔离/扫描/CI、模型及五角色越权回归全部 **NOT_RUN**，本任务无运行前置也不解锁它们。未来采用矩阵行内方法和现有 AC/SC 正反例验证，不用本检查器绿灯放行。

一次无显式 User-Agent 的补充内容请求返回 HTTP 403；此前使用任务标识的读取器已取得对应 200/标题/摘要。对照请求的显式差异为 User-Agent；使用读取器相同标识后 9 个补充内容请求均成功。未确认上游具体拦截机制，不将该现象断言为平台缺陷，不绕过认证或访问限制。读取器全量复查仍为 91 个可读。该现象仅涉及公开文档读取，不涉及平台部署。

## 评审与下一步

当前用户确认已记录，T-A02 文档任务 Done；不代签额外领域评审或 GitHub 审批。下一步可做 A04，A03 收敛仍需 B01/C01/D01。B01 获取 1.25 文档快照但仍需确认实际版本；C01/C07 获取可信来源/最终 ref 等未知项；D01 获取工具支持/情报边界。无新增运行接口、配置或迁移。
