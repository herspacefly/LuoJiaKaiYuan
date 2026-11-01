# T-A10 静态证据与复跑入口

范围：W1 `a10-policy-v0.1-draft`。仅验证文档映射、Schema、声明式设计场景及交接结构；不安装依赖、不运行上传代码、不启服务、不调用扫描器/模型。作者为 A 角色 AI；独立评审 pending；负责人现已明确接受 W1 交付并要求标 Done，见 [确认记录](user-confirmation.md)，不代表独立评审或真实平台通过。任务输入是基线 `25b61e301216247a266a348c721c4437605d94e9` 的设计文件，无未合并前置依赖。

从仓库根执行：

```bash
python3 docs/acceptance/evidence/T-A10/check_static.py
python3 docs/acceptance/evidence/T-A10/check_static.py --self-test
# 需要保存报告时（不是默认写文件）
python3 docs/acceptance/evidence/T-A10/check_static.py --report docs/acceptance/evidence/T-A10/static-report.json
git diff --check
git diff --cached --check
```

使用现有 Python 3 和已安装 `jsonschema`（Draft 2020-12，使用标准库补充严格 UTC 日期格式校验，避免可选 RFC3339 组件缺失时静默跳过），没有新增运行依赖/锁文件。若缺模块命令非零退出并说明原因，不自动安装、不跳过。检查器仅读本仓库受控文档/合成 JSON，不执行其中命令，不联网；`--report` 只允许写本任务证据目录。成功退出 0，任何缺映射/反例不符/结构问题退出非零。保存报告记录实际运行时刻、源 SHA、文件摘要和环境版本，报告自身与交接文件不做递归自摘要。

## 验证什么

- 安全方案恰有 01–24，逐项指向实际 backlog 任务、通用 AC 和专项 SC，且 SC 的用户项覆盖对应编号。保留 37 任务/115 矩阵起点核对，但允许合法新增，不以旧数量上限否决新条目。
- 例外 Schema 与未批准的无害示例；额外构造合成已批准记录验证结构，再拒绝 wildcard、缺绑定、漏独立审批、真实风险分类、接收缺 refs 摘要等反例。合 Schema 的申请仍须未来服务核验误报证据、身份、授权、时间、消费状态。
- `design-cases.json` 是**设计真值表**，不是服务请求或扫描结果。检查器枚举声明的阻断条件，核对正向及失败/过期/未知/伪造/覆盖缺口、真实密钥/恶意包通用例外、越权与部分恢复等设计结论。`CONTINUE` 仅表示这些示意条件不阻断，仍需未建成的真实门禁；不是合并/访问许可。
- `--self-test` 使用内存副本故意破坏映射、设计结论、Schema 和交接状态，要求静态检查能报错；不改真实文件，不伪造平台故障证据。

## 事实边界与后续验收

实际命令/结果见 [verification.md](verification.md)，机读结果见 [static-report.json](static-report.json)。未来真实 SC-01–43（含 P1 17/38/39）本次全部 `NOT_RUN`，本任务没有 Gitea/扫描器/Runner/模型运行版本可填。无业务实现、部署或动态处置测试；静态 PASS 不能用于平台放行。

[security-response.md](../../../governance/security-response.md) 给 C01/C08/C09 提供字段与状态设计；本 Schema 不替代 C 的正式 API 契约。时间比较、身份互斥、最长 24h、撤销、一次性与完整候选绑定属于语义约束，未来服务必须实现；JSON Schema 本身不能证明这些条件。真实 SC-27/40–43 由 B/C/D 在临时对象/隔离环境按原门禁执行。独立评审针对 PR 的明确 SHA，作者 AI 不签最终结论。
