# T-B04 执行记录

1. 目标：先交独立执行节点策略、资源/网络/凭据限额、受审探针和一次性销毁控制器，再到测试 ECS 动态验证。
2. 任务分支：`codex/T-B04-qwqwq397-execution-isolation`；基线 `51aaebbac5473f98650b66b969a14dbbdc0e7c6d`。
3. origin fetch/push 均核对为 `herspacefly/LuoJiaKaiYuan`，基线为 `ZhiXieYunShu(Zhang)`，未向 `MVP` 写入。
4. 前置 T-A05、T-B02 交接存在且满足开发/联调输入；B03 已合并但不是本任务验收替代。
5. 写入仅限 `infra/runner`、`infra/scanner`、B 基础设施索引和 T-B04 独立交接/证据。
6. 测试 ECS 只作专用测试节点；普通容器不是安全边界，ECS VM 才是平台外边界。
7. 当前不运行仓库/用户代码、扫描器或 CI，不把本地测试记为真实隔离通过。
8. 风险：动态探针未运行、官方镜像尚未在节点成功拉取/构建、D 独立复核未取得，均失败关闭。

## 阶段进度

- 阶段 1：核对项目、分支、前置交接、职责及验收边界。
- 阶段 2：经用户批准在 Workbench 只读检查测试 ECS；未部署、未安装、未启动容器，事实见 `environment-observation.json`。
- 阶段 3：完成 `tb04-isolation-v1` 策略、不可变镜像入口、探针/控制器、节点预检、扫描器不可执行契约和 D 复核计划。
- 本地 `manage.py check --require-resolved-image`、33 项单元测试、Python 编译与 T-B04 JSON 格式检查均 PASS；另有一项轻量 handoff 字段/枚举对照 PASS。
- 当前 Python 环境缺少 `jsonschema`，统一 handoff 完整 Schema 校验为 NOT_RUN；字段已按仓库 Schema 原文逐项对齐，不伪报完整验证。
- 阶段 4：从 Docker Hub 官方标签 API 解析 `python:3.12-alpine` 的 `linux/amd64` 摘要 `sha256:a61cbd76...3618b20`，锁文件校验 PASS；Registry 拉取通道曾超时，不能据此宣称镜像已拉取或构建。
- 经用户批准，通过 Workbench 将 12,157 字节制品上传测试 ECS；本机与节点 SHA-256 均为 `bb55d72a...e38f2ecb9`，安装到原本不存在的 `/opt/luojia/runner/`。
- 正式八个文件已安装；Linux 解包同时展开七个 macOS `._*` AppleDouble 辅助文件。它们不被代码或镜像读取、可以安全删除；用户指示本轮保留，已在 runner README 和部署证据中标记。
- 2026-11-11 本地收口 AC-ISO 第 4 项：新增 `run-suite`，在控制面启动/关闭两个无数据私网 canary，并实际触发 CPU 节流、内存超限、tmpfs 写满、PID 超限和墙钟超时；所有负例均要求精确清理和零任务容器残留。该实现尚未同步到 ECS 或动态运行，不能把本地测试记为真实通过。
- 已固定本地实现提交 `963b104d3bc9eb425df6b6bc84bb9518def1a3a3`，后续 ECS 部署和动态报告必须与该提交的受审文件摘要一致；尚未推送远端。
- 等待远程阶段批准期间，已用 `git archive` 从固定提交生成仅含八个正式文件的 15,966 字节干净制品，SHA-256 为 `a97d879b...6bf6b`；不含测试、缓存、仓库代码或 `._*`，传输/远端核验仍为 NOT_RUN。
- 宿主入口 `manage.py`、`node_preflight.py` 已用 Python 3.6 grammar 解析通过；容器探针按 Python 3.12 grammar 解析通过。该项只证明语法兼容，真实 ECS 运行仍为 NOT_RUN。
- 2026-11-11 通过用户确认的 SSH 密钥入口完成阶段二：远端制品 SHA-256 `a97d879b...6bf6b`、大小 15,966 字节及八文件清单通过；旧版八文件备份到 `/opt/luojia/runner-backup-pre-963b104`，最新版安装到 `/opt/luojia/runner`。远端八文件逐项匹配 manifest，权限为数据 0600/入口 0700。
- 用户要求保留的 AppleDouble 辅助文件共 8 个（含 `._.dockerignore`），未修改或删除；干净新制品不含 `._*`。
- 最新静态检查 PASS，探针 SHA-256 为 `72236f...21bb4c`；真实节点预检 10 项全 true、`ready=true`，仅监听 22、无容器、seccomp 可用、容量满足。镜像已按官方摘要拉取，但最新版探针尚未重新构建或动态运行。
- 阶段三最新版探针构建 PASS：基础 RepoDigest 为锁定的 `sha256:a61c...3618b20`、节点基础 image ID `sha256:407601...e8905`；探针不可变 image ID 为 `sha256:d14b22...a64a4e2`，策略/探针标签、`linux/amd64`、非 root 用户和固定入口均匹配。旧版悬空镜像按用户不删除要求保留；动态 suite 仍 NOT_RUN。
- 节点预检、镜像构建、四类拒绝、资源限额、两次销毁和 D 独立复核仍为 NOT_RUN；阶段 4 尚未完成，任务不标 Done。
