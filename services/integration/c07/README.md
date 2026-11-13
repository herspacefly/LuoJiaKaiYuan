# C07 实验探针

2026-11-13 当前交付：新版 B04 交接适配和完整只读引用快照已修复，68 项服务内检查通过。新增 `server_experiment.py` 为外置精确摘要准入的固定操作者实验，`collect_closed_entries.py` 仅核对已有平台维护边界。真实结果、复跑和限制见 [shared-demo](../../../docs/acceptance/evidence/T-C07/shared-demo/README.md)，采用决定见 [能力边界](../../../docs/contracts/c07-experiment/capability-decision.md)。旧 2026-11-09 段落仅作历史，不再以 KVM、独立节点或缺 B04 作为当前阻塞。

本目录是独立C07代码；最新基线已包含完成合并的C02 PR #12，本探针仍独立运行。Python≥3.12、运行和测试均为标准库；`pyproject.toml` dependencies=[]，无安装依赖/锁文件变动、Web服务或生产控制器。协议/37案例/21入口及限制见[实验协议](../../../docs/contracts/c07-experiment/README.md)。

从仓库根运行本地验证：

```sh
PYTHONPATH=services/integration/c07 python3 -m unittest discover -s services/integration/c07/tests -v
PYTHONPATH=services/integration/c07 python3 -m boundary_probe coverage --report .local/c07-coverage.json
```

先创建已忽略的`.local/`用于真实配置和临时报告；coverage不执行网络/对象解析，退出2表示证据/评审未齐。tests仅用合成响应、临时自建Git对象库与本机可信Git二进制，不运行样例代码、不接平台。覆盖报告不是验收PASS。

真实运行必须先取得B02/B04/C01/D03精确SHA与真实交接。复制[示例](../../../docs/contracts/c07-experiment/manifest.example.json)到`.local/c07-manifest.json`，由C AI核对填写；示例confirmed=false、B04及目标版本/身份未定，拒绝运行；D03原生清单、固定allow/deny OID与source SHA现已钉住。测试库owner/repo限c07前缀，初始状态固定，已知普通writer的API actor ID和repository ID必须匹配目标，Gitea实际`/version`也须匹配。

B04前置现兼容已合并的单服务器受限演示：仅认可源码`05d7d015f3307299c56012d62d7e90a59d069310`及其两位真实非作者AI复核，绑定复核/专项授权文件的精确SHA256。源码、评审主体或记录发生变化会拒绝，不能用任意新建的approved字段解锁；这不扩大B04的固定无害作业范围。历史D评审路径仍要求同源码和实际记录文件。只读ref快照保留Gitea的`refs/pull/*`及合法UTF-8分支；可写ref批次仍受原heads/tags白名单限制。

安全注入`C07_API_TOKEN`（普通writer）、`C07_GIT_USERNAME`/`C07_GIT_TOKEN`（同一测试身份的Git HTTPS）、或`C07_SSH_IDENTITY_FILE`/`C07_SSH_KNOWN_HOSTS`（测试SSH身份和可信主机文件）。不放在manifest、命令参数或Git URL。SSH主体与API主体的实际对应还需B服务端认证轨迹复核，不以两组配置自证相同用户。所有凭据是测试主体，不能是管理身份。API与Git均禁自动重定向/隐式代理，不关闭TLS/主机验证。

```sh
PYTHONPATH=services/integration/c07 python3 -m boundary_probe run --manifest .local/c07-manifest.json --case C07-01 --allow-test-write --report .local/c07-case01.json
PYTHONPATH=services/integration/c07 python3 -m boundary_probe coverage --observation .local/c07-case01.json --report .local/c07-coverage.json
```

`run`退出0仅表示已采集观察，report结果是OBSERVATION_ONLY，不是平台通过。退出2表示前置/配置/环境无法执行。首五例自动化HTTP/SSH receive；同名状态案例自动发送普通主体固定context，不自动合并。该通用 CLI 未实现其他入口、生命周期或原子竞态适配；本轮这些项目的固定服务器实验另由 `server_experiment.py` 执行，结果逐项见 shared-demo。不得把 CLI 的支持范围或其 coverage 结果当成服务器实验状态。

源Git对象只从明确D03固定清单取allow/deny commit。程序复制对象字节到全新临时bare库，不复制refs/config/hooks/alternates，执行fsck和cat-file后才发送固定refspec；子进程无shell、禁本地hooks/fsmonitor/credential helper及不必要Git协议；不发送不可信仓库脚本/工作流。这里只执行经过审核的Git工具，真实对象处理须在B04执行区，不能在平台主机补跑。

普通push不使用`--atomic`，以检验接收端整组拒绝；不提供force、force-with-lease、delete、远端管理或任意命令入口。所有目标ref均为`refs/heads/c07-<run>-allow/deny`，每例使用新run，首写必须是空测试库。异常产生的标记ref保留证据，不自动删除真实数据；清理由测试对象所有者另行确认。

实验代码不保证目标Git进程之外的网络/资源隔离：子进程墙钟/输出限制是补充，B04系统配额/最小网络仍必需。临时源必须为B/D审核后不可并发修改的D03样例；copy字节/文件数限制不证明目标展开对象/扫描阈值已生效。

历史 2026-11-09 的 45 项本地结果及 D03 89 案例/250 对象兼容材料保留在旧证据文件中；新版 B04 和此次真实实验已取代当时的缺资源说明。

复跑文档和交接检查：`python3 docs/acceptance/evidence/T-C07/check_static.py`。使用本机已有jsonschema，仅用于静态检查，运行探针和68项服务内测试仍无第三方依赖。
