# T-B04 执行记录

1. 目标：在独立 ECS 上交付固定受审探针、网络/资源/凭据限额与一次性销毁证据，不运行仓库或用户代码。
2. 分支：`codex/T-B04-qwqwq397-execution-isolation`；基线 `51aaebbac5473f98650b66b969a14dbbdc0e7c6d`；origin fetch/push 均为 `herspacefly/LuoJiaKaiYuan`。
3. 前置 T-A05、T-B02 交接已核验；B03 已合并但不代替本任务验收。
4. 安全边界是与平台/数据库分离的 ECS VM；Docker 只作受限销毁单元，普通 Compose 分网不当作充分隔离。
5. 范围仅含 `infra/runner/`、`infra/scanner/`、本任务证据与交接；未实现或启动扫描器、CI、B05 作业。
6. 固定输入为源码 `a0b3004f9fac6a42f968321ac49ddfe49d10a028`、策略 `6ebea2…e152`、探针 `c6005f…3ee` 和镜像 `sha256:e2159c…0bce`。
7. 风险边界：节点无 KVM、Docker daemon 有预配置镜像镜像站、低配测试节点需在生产不可信作业前重置/重验；D 独立复核仍待执行。

## 已完成

- 实现 `tb04-isolation-v1`：摘要锁定构建、非 root/只读/无 capability/无网络/无宿主挂载、CPU/内存/PID/tmpfs/墙钟限制、两轮标记和精确清理。
- 本地静态检查、Python 编译、36 项单元测试和 T-B04 JSON 检查 PASS；安全策略弱化、可变镜像、凭据环境、路径权限、tmpfs 所有权及清理失败路径均有反例覆盖。
- 最终八文件制品 `T-B04-runner-a0b3004.tar.gz` 为 16,101 字节，SHA-256 `e7449350…1cdc`；本地/远端摘要、清单、逐文件哈希和权限一致。
- 初次 ECS 前置与事后预检均 10/10 PASS：Docker 26.1.3、seccomp builtin、2 CPU、约 3.48 GiB、cgroup v1、无已有容器、仅监听 22。
- 2026-11-11 Docker 已变为 29.9.3；授权补齐宿主工具和用户级 Python 3.12 后，用哈希一致的正式八文件与同一不可变镜像重跑完整动态 suite 和事后预检，四类拒绝、全部资源反例、超时、两轮销毁及 10/10 预检再次 PASS，最终仅监听 22、容器 0。证据见 `runtime-revalidation.json`。
- 官方 Python `linux/amd64` 平台摘要固定为 `sha256:a61cbd…8b20`；节点 RepoDigest 匹配。daemon 有预配置镜像站，因此不宣称已证明 Docker Hub 直连路径。
- 动态 suite PASS：四类目标宿主控制面均可达；两轮 `--network=none` 作业内均为 `ENETUNREACH`；UID/GID 65532、无非回环路由和禁用路径、第二轮无旧标记。
- 资源负例 PASS：CPU 0.5 配额实际节流、128 MiB 内存子进程被终止、8 MiB tmpfs 返回 `ENOSPC`、PID 32 返回 `EAGAIN`、5 秒墙钟超时后容器销毁。
- 失败关闭 PASS：缺少拒绝类别、可变镜像和凭据环境注入均被拒绝；最终任务容器 0、临时 canary 关闭、监听恢复为仅 22。
- 动态调试中发现并修复三项真实缺陷：镜像脚本属主/权限、Python 3.12 对不可访问路径的 `PermissionError`、tmpfs 默认 root 属主；每项先补测试再部署回归。
- 用户要求保留的 8 个 `._*` AppleDouble 文件仍在节点上；它们可安全删除但不执行、不入镜像、不计入正式制品。
- T-B04 提交均正常推送到 `origin/codex/T-B04-qwqwq397-execution-isolation`，远端基线未变化；未强推、未写默认分支。

## 待完成

- 由 D 对固定源码与 `docs/acceptance/evidence/T-B04/` 动态证据做具名独立复核；作者 AI 不冒签。
- 本机只有 GitHub SSH 推送能力，无 `gh`/`hub`、API Token 或 HTTPS 凭据；分支已推，需由成员通过 GitHub 新建 PR 页面创建指向 `ZhiXieYunShu(Zhang)` 的 PR。推送或 PR 不等于验收通过。
