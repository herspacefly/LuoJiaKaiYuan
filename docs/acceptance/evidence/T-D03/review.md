# T-D03 审查与修复复核

2026-11-09，Codex 源码审查；不是 B/C 人工签署或 GitHub Approve。原审查 head `b14b8e8611efc38ed9a2e86f4bdf40f505bc62ce`，修订源码 `0cb9437f0c496c7a72b97f57de32e90766cec02e`。

原 P2：D01 原生密钥配方要求近似负例和被 ignore 隐藏的同一正例，旧版本只提供正例/环境占位负例，ignore仅放LJ标记。只认 `ghp_` / `github_pat_` / `glpat-` 前缀的错误替身也能答对旧题，不能发现长度匹配退化。

已修复：10种形状各补缺前缀或BEGIN、短负例、原样正例加ignore，共30条。ignore复用原token blob并关联source_case_id；同时把原标记样例中无效的 `*` 指纹改为真实 `file:rule:line`，TOML使用 `[[allowlists]]`。固定上游[指纹实现](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/detect/detect.go)支持全局指纹，不需要循环引用自身commit SHA。

离线形状参考来自[固定上游配置](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/config/gitleaks.toml)，Git blob `256f64790ea6d954f0041024be2938089ae1e7a7`，7条正则/熵字段经独立读取核对一致，并保留MIT通知。该参考不是生产profile或扫描器，私钥负例需缩短整个正则跨度而非仅设63字符正文。

复验：修复前新增3项回归产生43个预期失败；修复后完整31项通过，覆盖原始历史、多ref/边界、形状/故障替身、拒绝篡改/特殊文件及10项授权状态正反例。源码复核未发现新增阻断问题；未引入checkout、样例执行、安装、扫描或模型调用。

审查代码集合（generate.py、check.py、test_generate.py、test_check.py、native-rule-shapes.json、native-rule-shapes.LICENSE、expected-manifest.json）的按文件名排序SHA-256映射摘要为 `81287e8210191fe76af551ac1517372b6af42b63073acd24cfe354096a59af9d`。完整验证环境和边界见 [verification.md](verification.md)。

结项依据为[本次用户授权](user-confirmation.md)和实际本地检查；B/C具名意见与下游真实扫描/平台/CI验收继续NOT_RUN，不将AI复核充作成员批准。
