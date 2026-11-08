# 集成服务（C）

T-C02 已实现标准库 Gitea REST 客户端及受控 API 探针；尚无 Web 服务、数据库或任务队列。C01 的 W1 文档已经完成，但基础接口冻结与 worker 待决项不因本客户端出现而自动通过。后续会话/事件/可信合并与处置分别属于 C03/C04/C07/C08/C09，本次不实现。

服务边界继续有效：通过Gitea正式API和独立integration数据库角色集成，不读写Gitea内部表，不重写账号/Git服务；输入限用户明确请求或已授权签名事件。后续合并控制身份必须与用户/worker分离，同名status不是可信证据，最终ref不可控即受阻。FastAPI仍是候选，本次无框架采用决定。安全验收沿用[安全方案](../../docs/security/code-security-plan.md)，不因本地客户端测试而放宽。

客户端位于 `luojia_gitea/client.py`，支持 `/api/v1` 下的仓库、PR 分页和错误处理。运行环境 Python ≥3.12；运行与测试均只用标准库，`pyproject.toml` 的依赖为空，无需安装、额外依赖锁或启动平台。TLS 使用系统信任库，不关闭验证；企业 CA 由 B 在受控环境配置。

从仓库根执行：

```sh
PYTHONPATH=services/integration python3 -m unittest discover -s services/integration/tests -v
PYTHONPATH=services/integration python3 -m luojia_gitea.probe --help
```

测试只使用合成响应和本机临时 HTTP 替身，不接真实平台、不执行仓库样例代码。共享 `tests/integration/` 未修改。测试和真实联调结果分别见 [C02证据](../../docs/acceptance/evidence/T-C02/README.md)。

## 客户端约束

- 基地址来自 B02 受控实例清单，必须以 `/api/v1` 结尾，支持固定子路径；禁止 URL 凭据/query/fragment、GitHub API 地址和路径穿越。不可把外部用户输入直接当实例地址。HTTP 只允许显式启用的数值 loopback IP；`localhost` 不能靠域名解析默认获得明文例外。
- PAT 每次从配置提供器重新读取，仅注入 `Authorization: token ...`；不缓存授权结论。环境变量名不是凭据；不接受 CLI 明文 Token 参数。当前 PAT 客户端不实现 OAuth2 流程（C03）。
- 禁环境代理、自动重定向及跨站分页；Link 仅用于核对同origin/路径和下一页参数，实际请求地址由本地构造，不跟随上游任意URL。不注入管理员/Sudo头。
- 分页默认 limit50、最多200页/10000项。按唯一正整数id拒重复，拒绝变化/非法total、缺项、畸形数据/Link、额外query或无限分页；无total时即使短页也继续到空页，以容忍服务端页大小钳制。检出不完整即抛错，不交付部分列表当成功。
- offset分页不能提供并发快照一致性。真实验收必须冻结临时数据，与独立已知ID清单精确比对；总数相同的并发替换不能仅靠分页自证完整。
- 单响应2MiB、单请求体64KiB、socket超时5秒；GET最多重试2次（只对429/502/503/504和传输故障），每次等待最多5秒。Retry-After支持整数秒/HTTP日期，超过预算直接返回可重试元数据，绝不提前重试或无限等待。socket超时不是端到端硬截止，部署层另设总时限/出口策略。
- POST不自动重试，避免超时后重复产生对象。401/403/404不重试，不把失败解释为授权。原始上游文本/URL/响应体不进入错误消息或探针日志；仍需调用方保护返回的业务数据，勿直接打印。
- 来源：Gitea 官方 [API usage](https://docs.gitea.com/development/api-usage/) 的 PAT header、page/limit、Link/X-Total-Count 约定；目标版本的实际路径/响应仍须以 B02 的 `/swagger.v1.json` 和实例为准。未以 GitHub REST 代替 Gitea。

## 真实 AC-API 操作

前置是 B02 的 `handoff.json`、`readiness.integration_ready=true`、准确source SHA，以及 URL/API/精确版本、稳定临时库和角色清单。C01基础契约及评审状态见 [交接](../../docs/planning/ai-handoffs/T-C01/handoff.json)。本客户端只用 Gitea REST，不依赖尚未冻结的 worker/租约字段。

1. B 在专用测试实例准备同一账号的 reader 和 writer PAT。reader 至少具备读取本人和指定仓库/PR所需scope，writer只多授予该测试写入所需权限；禁止 `all`/admin。另备无权账号 PAT 与同一已知账号的可撤销 PAT。权限scope实际行为由本测试验证，不以字符串自证。
2. 至少两个临时仓库、目标库至少两个PR，用独立已知id清单（不是本次被测分页结果）填manifest。写入目标SHA必须存在；另备授权writer可读而outsider/匿名不可读的真实私库。保持数据静止，避免分页并发漂移。
3. 将 `probe.example.json` 复制到已忽略的 `.local/c02-manifest.json`，填写真实B02 source SHA/版本/测试对象，`confirmed_test_instance=true`。每轮用新的 `c02-*` tag前缀。凭据通过安全注入的 `C02_READER_TOKEN` / `C02_WRITER_TOKEN` / `C02_OUTSIDER_TOKEN` / `C02_REVOCABLE_TOKEN` 环境变量提供，不写入manifest或命令行。自动重置/删除真实对象不在本探针内。
4. baseline阶段明确启用测试写入：只读PAT尝试在指定临时库创建 `<前缀>-read-denied` 应403；同一账号writer创建 `<前缀>-writer` 应成功且指向指定SHA。只读写入若意外成功，本次FAIL；标记tag留作证据，不自动删除。先验证相同身份/读取/分页才尝试写入，先证明私库存在才验无权404。
5. 另由拥有者通过安全界面仅撤销该专用revocable PAT，保留同一原Token在原配置位置，运行revoked阶段。必须引用同fixture/B02 source的成功baseline；撤销后 `/user` 应401，不能以403冒充撤销。探针不创建/撤销Token、不持有管理员凭据。若替换成其他无效Token，只能证明无效输入被拒绝，不能宣称已验证撤销；由测试操作者保证配置未换并记录撤销操作时间/对象标识（不记Token）。

示例命令（先由B提供真实配置，不原样执行占位文件）：

```sh
PYTHONPATH=services/integration python3 -m luojia_gitea.probe --manifest .local/c02-manifest.json --phase baseline --allow-test-write --source-commit <C02被测SHA> --report .local/c02-baseline.json
PYTHONPATH=services/integration python3 -m luojia_gitea.probe --manifest .local/c02-manifest.json --phase revoked --baseline-report .local/c02-baseline.json --source-commit <C02被测SHA> --report .local/c02-revoked.json
```

退出0只代表对应阶段通过，退出1为用例失败，退出2为配置/前置受阻。baseline或revoked单独PASS均不是整个AC-API通过，真实限流/故障和独立评审还须补齐。报告仅含固定用例标签、状态序列、错误码、版本与输入SHA，不写原始库/PR内容、URL或凭据。脱敏复核后才能选入证据提交。

上游故障与限流：B另提供明确受控代理/故障注入环境、限额和恢复操作。在其测试端点复验503/断线/超时不放行、429及真实Retry-After/恢复；使用此Client记录状态与等待次数，不向未知/生产实例刷请求，不为制造故障停掉身份不明的服务。尚未提供条件时记录NOT_RUN，本次协议替身只验证重试算法，不声称平台限流已开启。
