# T-B04 进度

1. 目标：只交执行区配置、受审无仓库代码探针及证据，不启动 CI/扫描。
2. 顺序：核对规则/现场 → 本地实现与合成测试 → 独立节点动态探针 → D 复核。
3. 基线：`fda98fab2c9e5d2079cd425c65bc5635c7749e4b`，A05 Done。
4. B02：远端分支 head `e54a79398b51bddfd9e57a008c4cf3404dfd50af`，交接 source `ed9185bc1f284874f89a4ab823ea9c2238f55d47`，Draft PR #15；未合入、未验收。
5. 当前没有已确认的独立执行节点/网络清单；真实动态部分受阻，不在平台补跑。
6. 范围：`infra/runner/`、`infra/scanner/`、本任务交接和证据；D 测试只交方案。
7. 风险：KVM/镜像/宿主包尚未在目标节点验真；普通容器分网不能替代。
8. 保留用户已有 `docs/governance/workflow.md` 换行改动，不提交；GitHub 实际账号 JJLR7。

## 2026-11-09 开工

- 已执行 Git 状态、日志、文件清单、origin fetch/push、fetch/default branch 核对；从最新默认分支创建 `codex/T-B04-qwqwq397-isolated-execution`，无 D03 或 B02 未合并提交夹带。
- 读取用户列出的现有规则/设计/交接模板；本基线没有 T-B04 旧交接、B02 配置或目标节点清单。B02 记录通过 `git show origin/codex/T-B02-qwqwq397-controlled-platform:…/handoff.json` 读取，不访问另一个工作副本或真实凭据。
- 候选：KVM/QEMU + systemd 一次性无网 VM；不注册 Runner，不执行扫描器或仓库内容，不改变核心 ADR。

## 本地实现与验证

- `infra/runner/` 实现严格节点清单、review/bundle 绑定、全量宿主包锁、上游镜像签名和 SHA 校验、固定 NoCloud seed 准备、KVM 无网 VM、systemd 资源/网络/设备限制及销毁证据采集；所有动态入口固定为受审合成探针，不接受仓库任务。
- `infra/scanner/README.md` 说明同一执行边界与 D 的后续接入；`review-plan.md` 先交 D 审配置/探针，再跑动态套件；没有修改 D 的测试/扫描代码或公共契约。
- 实际命令：`python3 -m unittest discover -s infra/runner -p 'test_*.py' -v`：25 项 PASS；全部为可信合成/明确替身，不连接实际目标、不运行 VM 或 guest 负载。覆盖同宿主、待审/漂移、签名故障、网络错误不能冒充拒绝、假成功/缺覆盖/残留/超时判定。
- 实际命令：`systemd-analyze verify infra/runner/luojia-b04-probe@.service` 退出 0；`manage.py plan --inventory infra/runner/node.example.json` 退出 0 且 execution=NOT_RUN；`launch.py baseline-a` 及本机 `manage.py gate --inventory …` 均预期退出 2，证明本地拒绝执行，**不是实际网络隔离证据**。
- 汇总入口 `python3 docs/acceptance/evidence/T-B04/collect_checks.py` 六项 PASS，保存 argv/stdout/stderr/退出码/hash。使用环境已有 jsonschema 4.10.3 另验证 handoff Schema、18 项产物/相对链接/来源 hash；未安装新依赖。证据见 `local-checks.json`、`document-checks.json`。
- 官方公开文档与固定 Ubuntu SHA256SUMS 五项 HTTP 读取成功；freedesktop.org 工具抓取超时后改读官方 systemd v255 源文档。只采元数据，未下载/执行镜像、未验签；目标发行包/安全公告仍需在节点确认。
- 真实平台/执行节点/扫描/CI/网络/资源/销毁/下一作业残留全部 NOT_RUN；预审和最终独立评审 pending。开发 true，联调 false，验收 false，任务未 Done。
- 提交前修正成功 unit 被 systemd 回收导致证据丢失的竞态：RemainAfterExit 保留真实终态，记录后 stop，再观察清理；补回归拒绝 running/空 InvocationID 的假成功，25 项实际通过。

## 分支与 Draft 交付

- 暂存 22 个本任务文件；检查完整暂存差异、路径范围与敏感模式（不是完整 secret 扫描），`git diff --cached --check` 退出 0。用户 workflow.md 改动未暂存。
- 实现与本地证据提交 `cf099dd3746259dc6aa7aa1a67c70b30b4427601`，该 SHA 为 handoff 的受检源码；后续交接记录提交不改该源码，不为包含记录自身无限提交。
- 推送前再次 fetch、核实 origin fetch/push 和远端默认分支，完整待推仅本任务提交，无 B02/D03 未合并实现；正常 push 到 `codex/T-B04-qwqwq397-isolated-execution` 成功。未改默认分支、MVP、远程保护或权限。
- GitHub 返回 [PR #16](https://github.com/herspacefly/LuoJiaKaiYuan/pull/16)，实际 `draft=true`、base=`ZhiXieYunShu(Zhang)`、作者 `JJLR7`；不是 WIP 降级。PR 明确禁止合并与 CI/扫描放行，记录 A05/B02 SHA、分层状态、实际命令/证据及待审项。未请求自批、自合或伪造 D 评审。
- 当前交付状态 Draft：本地独立成果 true，联调 false，验收 false；B04 未 Done。下一步输入是独立节点/网络/宿主材料和 D 实际预审，之后由本任务 AI 继续真实部署/验证/修复。
