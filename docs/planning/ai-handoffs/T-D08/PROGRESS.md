# T-D08 进度

1. 目标：固定 Gitleaks profile、只读对象协议、全可达历史与受限演示交付。
2. 范围：scanner/服务内测试、D08 证据和三份交接；不实施 B08/C08。
3. 开工：工作区干净；origin fetch/push 均为 herspacefly/LuoJiaKaiYuan。
4. 基线：fetch 发现远端历史改写；保留原本地默认分支，从 9e0d081 创建本任务分支，不重写历史。
5. 当前已完成索引为16项（新增D02），不重做已交模块；未发现本任务已有PR。
6. A05/D01/C01开发前置及D03/B04/C07已有产物；W1草稿不等于正式worker接口冻结。
7. 顺序：固定规则/输入/范围→脱敏与故障替身回归→B/C配置方案→有准入后真实检查→独立评审。
8. 风险：B04仅准入probe.py；scanner专用镜像/只读输入/结果通路尚未激活，不在宿主补跑。
9. 验证：可信合成Git对象与显式工具替身；真实扫描、接收及清理分别记实际状态。
10. Done须本轮真实正反例与非作者评审；作者不冒签。

## 2026-11-14 本地交付

- 固定上游七规则，仅保留regex/entropy/keywords，移除全部allowlists；保留MIT并锁定source/profile/发布包/二进制摘要。`prepare_tool.py`实跑返回ALREADY_PREPARED_NOT_EXECUTED，工具0400，无真实执行。
- objects实现SHA-1闭包验证，初扫/规则重扫/reconcile与更新refs完整祖先保守增量；tag/中间提交/跨ref不按最终树省略。无checkout、仓库路径落盘、hook/依赖执行或网络。
- engine提供固定stdin进程适配、空ignore/独立环境、脱敏与总超时；report.usable默认拒绝缺来源/清理、过期/错绑定/规则/覆盖的结果，不签发许可。
- 实跑38项服务内检查（显式工具/进程替身）和3项D03协议回归通过；D03的50原生样例按原字节送达工具双，不代表原生命中。日志见evidence/T-D08。
- `python3 services/scanner/check.py`通过profile/完整handoff Schema、依赖source记录、文件与源码摘要；Python AST解析和修改README本地链接检查通过；`git diff --check`通过。
- B/C具体文件方案已交，跨目录授权问题已提出并等待答复；没有改infra或服务器。真实扫描/隔离检查与非作者评审NOT_RUN，只交Draft，不标Done。
- 所有TemporaryDirectory已自行清理；保留后续有用的被忽略工具字节与正式证据。没有创建远程测试refs、账号或容器。

## 推送与PR

- `git diff --cached --check`、暂存27文件范围与敏感凭据形状检查通过；首个源码提交 `1abf0ef`（完整SHA见handoff）。作者使用已核对JJLR7账号的GitHub noreply身份，无用户真实邮箱/凭据写入。
- 推送前再次fetch，远端默认仍为9e0d081；全部待推仅T-D08首提交，origin fetch/push正确。正常`git push -u origin HEAD:refs/heads/codex/T-D08-JJLR7-controlled-secrets`成功。
- 创建并只读核实 https://github.com/herspacefly/LuoJiaKaiYuan/pull/21 ：OPEN、isDraft=true、作者JJLR7、base=ZhiXieYunShu(Zhang)、head为本任务分支。未使用WIP降级，未合并/改保护/改权限。
- handoff回填实际source SHA/PR与draft模式，非作者review保持pending；本轮只更新交接记录，不改变已测源码，不为包含自身无限提交。

## 恢复执行理解（2026-11-14，当前授权替换）

1. 继续原分支/PR21；中断时仅新增本任务授权记录、Dockerfile及prepare.py，保留继续。
2. 当前用户已授权D08所需跨目录/生命周期配套、服务器专用环境及真实扫描，不再等待B/C实施或批准。
3. 本轮用作者严格自查形成真实技术结论；不伪造独立评审，用户例外见configuration-authorization.md。
4. 先核实现有服务器与专用daemon，再完成worker/controller/固定输入与报告通路、测试和实际运行。
5. 输入仅D03固定无害数据；原生七规则与历史/ignore/故障/预算/清理都要本次实际证据。
6. 不执行仓库脚本/依赖/hook，不提供宿主挂载/socket/特权/平台密钥，不实现B08/C08。
7. 先封存被验源码SHA与自查，再准备固定镜像；逐次执行/销毁/残留分别记录。
8. 风险：readonly输入及tmpfs输出需修正原提案，缺规则/故障/限额不能降级放行。

## 受验源码与专用环境

- `c77bf9f19afc09c822869fb95a206b8585ecacbb`封存运行源码；31+38+3+118=190项本地检查通过，严格作者自查记录见technical-self-check.md/author-self-check.json。当前用户接受作者自查，不冒充独立审批。
- Workbench实查：root身份；系统Python3.6不改，现有venv Python3.12.16；专用daemon为8c298ed1-2c1c-4681-80df-0564c5a3e3ad，root=/var/lib/luojia-b04，独立containerd/socket/namespace正确；初始作业容器0，2GiB盘余1.8GiB，平台三服务健康。
- prepare.py以本地已提交源码生成70个封存case：D03原始native50条，另有D03字节派生历史/ref/tag、独立marker规则更新及有界故障仪表，均不是未知上传。传输包不含凭据。
- 服务器D08目录 `/opt/luojia/d08-c77bf9f`；在原专用daemon离线构建镜像 `sha256:bfc31f9d559213c596fba66cc3d1649826faaab12e2fd740a65c1369bbba9413`，不修改原B04或平台配置。实际扫描suite已启动，逐次保存执行/脱敏报告/销毁证据；最终结论待完整结果。

## 首次真实试跑缺陷与修复

- c77bf9f首次试跑在22条记录后的`native-cross-ref`触发10秒墙钟；状态timed_out，cleanup=clean/residue=false，suite exit1，原始脱敏证据保留real-first-run-timeout.json，不记本次验收通过。
- 分析为逐对象启动Gitleaks带来重复初始化开销。改为私有临时目录中的独立OID文本文件，一次Gitleaks dir扫描并按File精确映射；不同对象不拼接、仓库文件名/ignore不能影响目录。8/10秒预算未提高，历史范围未缩减。
- 新增4项batch回归覆盖单进程/对象独立/精确报告映射/超时killgroup/总发现预算；31+42+3+118共194项通过。追加独立新ref和新tag实际样例，封存case由70增至72。

## 本轮完成（受限演示）

- 修订受验运行源码 `18051ca5d9d92ff7c1575f6db294951c025167d7`；当前镜像 `sha256:a9816b61fbfcb3176e9c0fd8e2085b4d9f01698c30e28d1b8677eefce272b5ae`，包摘要cc3cf922...；作者自查记录按明确用户例外更新，非独立签署。
- Workbench真实suite exit0/ok=true：72固定case，74条执行记录=72次worker返回（包含7个预期failed/partial/unknown故障）、1timed_out、1cancelled；50原生native样例20正阻断/30负无对应发现，ignore样例仍命中。
- 原失败的跨ref以及新branch/tag/多ref/中间删除/重命名/增量/rules/reconcile全部符合预期；独立demo规则更新确实发现D03历史marker，正式七规则不加测试规则。
- 实际job只读输入/root、UID65532、四类网络拒绝/无宿主挂载或凭据、fresh tmpfs；实际inspect预算/security配置逐轮记录。所有运行环境均销毁，真实取消/超时后无残留。
- 清理失败为真实停止容器+仅rm返回失败的有界控制面注入，持久化共享paused并拒绝新job；恢复精确回收。另由新原B04控制器实例回收真实D08孤儿，随后重跑扫描通过，不冒称宿主/daemon重启实测。
- 完成后专用作业容器0、paused=false、平台三服务身份/image/健康不变。清理旧c77镜像/旧部署和两份传输包；当前镜像/封存来源/固定输入/activation、B04审计与正式证据必要保留；本地旧context与传输临时包亦已精确清理。
- handoff三层ready=true、status=done（仅本轮固定无害D08演示），BLOCKED无；B08/C08/生产/任意上传及完整AC-ISO不在完成声明，不把其当本轮阻塞。
- 本次文档/交接只整理真实结果，不改受验运行源码；静态Schema/输入源记录/AST/链接及暂存敏感形状与git差异检查通过。PR21更新为待审，未自批、自合或修改远端管理设置。

## 2026-11-14 PR审查修复

用户明确以D08为目标，授权原PR内修复、合并与精确清理。本次修复提交31d691f使容器替身测试不再依赖作者本机Gitleaks下载物；干净副本33项通过，另有42+3+118项本次回归通过。原封存服务器运行源码18051ca的扫描/控制器等14个文件与修复提交完全相同，本次真实复跑仍绑定该旧镜像，不伪称新源码已部署。评审、实际结果与下游边界见[review](../../../acceptance/evidence/T-D08/review.md)。服务器74条执行全部符合预期，客户端300秒超时与实际完成分别留档；独立后检无残留、未暂停、平台健康。PR #21已合并为83ee87a，D08远程/本地/tracking分支已精确删除，B05现场保留。
