# T-B08 PR #28 技术评审与修复

**结论：按负责人专项授权接受本轮固定无害演示，已知阻断项均已修复。** 最终源码 `2cda69817766854bab9f104ab03b074feaebe8ce`，80 项真实判定、4 条独立观测，清理 PASS；本次补丁未另请第二位评审者复审。

本次先阅读原 PR `23d77210c935449ab58c79f0b88402eb1594fa90` 的完整实现、Gitea 接收调用链、D08/B04 接口和历史真实报告，再做无害复现。原作者为 `qwqwq397`；本次审阅及修复由负责人委托的 Codex 会话完成。[专项授权](user-authorization.md)明确可在原 PR 修复、自主合并并精确清理；没有独立人类签名，也没有另外一位评审者复审本会话补丁。

## 发现与处理

| 级别 | 原实现的功能问题 | 修复及验证 |
| --- | --- | --- |
| P1 | 自动初始化新库会在安装 B08 hook 前发布首个提交；tag API 可直接创建未经接收检查的标签。普通 writer 两次均返回 201，见 [真实绕过](review-bypass-before.json) | 新增 `b08.Caddyfile` 默认拒绝演示入口。后端只供可信维护；固定提交路径仍执行 hook/真实扫描。普通 writer 和站点管理员均验证自动初始化、fork/模板、tag/Release 等入口返回专用 403，引用及未知仓库清单不变 |
| P1 | `b08_hooks.py verify` 不检查真正调用策略的 Gitea delegate/native 脚本；丢 delegate、设置 `core.hooksPath` 跳过 hook、软链接仓库被忽略时仍可 PASS | 固定本轮精确镜像生成的 bash 调用链，检查内容/类型/模式；拒绝全部 hooksPath 覆盖（含空值）和软链接。删除 delegate、空脚本、缺 native、两种重定向与软链接均有拒绝回归；不重写 Gitea 原生 hook |
| P2 | 两个 Git 遍历管道中子 shell 的失败不会终止外层，可能继续使用不完整清单 | 改为独立文件与显式错误传播；复现由原先继续执行多个后续步骤变为首次 OBJECT_WALK 即终止 |
| P2 | 原 hook 只有 curl 的 20 秒限制，前面的输入/fsck/遍历没有总时限；直接终止 D08 Python 也会跳过 finally 清理 | 输入限制 1 MiB，完整 hook 45 秒 watchdog，并终止独立 Git 进程组；特设真实 BusyBox 缩短时限探针。D08 超时先 SIGTERM、给 finally 10 秒清理机会；Unix HTTP 读超时 5 秒，activation 精确绑定 source/image/manifest |
| P2 | 原网页/API、维护和若干负例只检查失败或 refs 不变，可能把认证/表单错误或提前拒绝算成保护生效；三份交接仍写 PR 未创建 | 要求 B08 明确拒绝码或入口专用标记，扫描案例要求来自 D08 的拒绝；恢复期间关闭 HTTP 和 SSH，重装后测真实密钥拒绝及 SSH 干净首写。更新 PR/交接/任务入口 |

依据包括 [Gitea 28.3 接收模板](https://github.com/go-gitea/gitea/blob/v28.3.0/modules/git/hooks.go)、[新库初始化](https://github.com/go-gitea/gitea/blob/v28.3.0/services/repository/create.go)、[tag 创建](https://github.com/go-gitea/gitea/blob/v28.3.0/services/release/release.go)及当前镜像生成脚本。最终模板以真实镜像中的 bash/换行字节为准，不将浏览器源码显示视为安装成功。

## 复验边界

本地最终复验为 135 + 33 + 42 = 210 项，包含 21 项 B08 测试；见 [完整日志](review-local-tests.txt)。先有三项安装核验失败复现和对象遍历错误传播复现，再修复。原主程序和本次新增的失败记录均保留；[中间报告](review-intermediate-results.json)与[拒绝诊断](review-rejection-diagnostic.json)不冒充最终报告。

本轮只接收固定受审无害输入。HTTP 为临时容器 loopback，TLS/HTTPS 不在本次复验内；恢复只覆盖仓库文件/hook，不替代 B06 整平台恢复。不同版本升级、任意用户仓库、生产及完整 AC-PUSH 仍未验收，现役平台保持维护模式。原 B03 签名/作者证据仅作为前置引用，本次没有重做或扩大该结论。未开展 C08。

最终源码、真实结果、文件摘要及结项判定以 [verification.json](verification.json) 和 [review-real-results.json](review-real-results.json) 为准；本页的负责人授权合并不等于生产开放或跨领域人类签署。
