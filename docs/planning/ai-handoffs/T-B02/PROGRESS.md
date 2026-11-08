# T-B02 执行记录

1. 目标：受控核心平台的 Compose、凭据、TLS/SSH/URL、持久化与可执行维护入口。
2. 基线：`bb40e0a3d0901c5b7aa46bf2a73186191a0a8b0b`，干净独立工作区，任务分支 `codex/T-B02-qwqwq397-controlled-platform`。
3. origin fetch/push 已核对唯一协作库；远端默认分支 `ZhiXieYunShu(Zhang)`。
4. A05 文档 Done、PR #11 合入，可开始本地受控实施；核心正式采用与独立评审不代签。
5. 顺序：官方候选/摘要 → 配置/凭据与关闭入口 → 静态/合成反例 → 可行的真实启动/持久化 → PR/交接。
6. 写入只限 infra/platform、B 开发说明及本任务证据/交接，不改 C/D 契约、A 公共任务表。
7. Engine 29.9.2、Compose v5.6.1 当前可达；与候选版本有差异，运行前核对兼容/公告。
8. 风险：候选镜像/摘要可能无法核验；无独立执行区，不运行扫描/CI/上传代码；不公开平台写入。

## 输入与现场

- 阅读用户要求的 14 份必读材料及 handoff Schema；B01/A03/A05 为设计与前置来源，不继承运行结论。
- 当前 Git 认证为 `herspacefly`，提交身份沿现有配置；B 是本次任务角色，不伪装 `qwqwq397` 登录。
- fetch 后远端 HEAD 仍为开发基线；未修改远端配置/保护/权限。

## 实施与验证

- 新增三服务 Compose、Gitea/Caddy/PG 模板、官方 index/amd64 锁、六项独立随机秘密初始化及维护/运行探针；秘密仅在忽略目录，未输出真实值。
- 实跑官方 registry 查询 3/3 匹配；`manage.py init/check` 通过，重复初始化/坏权限/镜像漂移等由合成反例验证。
- 本地单元/协议替身：40 tests 通过；发现并修复 JWT 格式、配置错误脱敏、自有标记失败清理。源与结果见 T-B02 evidence。
- 原生 Caddy 2.11.9 官方发布包 SHA512 与二进制 SHA256 已校验；真实配置/TLS、13 条合成上游路径和错误 CA 拒绝通过。复核发现原生站点默认通配监听，已改回环 default_bind 并在运行前检查适配后的两个监听地址。
- `manage.py up` 退出 1，实际 Engine 补丁不足；`verify_runtime.py` 记录 BLOCKED。未创建 Gitea/PG 容器、账号或仓库，真实部署/数据库隔离/持久化/SSH 正例 NOT_RUN。
- `stop/down/status` 针对本次空项目实跑退出 0，不当作真实启停通过。测试只关闭自身原生进程，未停无关进程/删除数据。
- 已同步开发指南及平台手册；根入口/公共提示词/infra 父入口的旧状态只提供 coordination.patch，`git apply --check --unidiff-zero` 通过，未越界修改。
- 非作者 AI 做技术复核并修复发现，不是 A/B/C/D 独立领域批准；正式采用、签名/SBOM、真实运行与独立评审待补，不标 Done。

## 远端交付

- 已检查代码提交：`65eafe434677acdffdf623390e84a10144f7311c`，Conventional Commit；仅本任务 28 个文件。
- 推送前 fetch、origin fetch/push、远端默认分支及完整待推范围均重新核对；基线仍为 `bb40e0a`。
- 已正常推送 `codex/T-B02-qwqwq397-controlled-platform`；真实 Draft PR [#15](https://github.com/herspacefly/LuoJiaKaiYuan/pull/15)，显式目标 `herspacefly/LuoJiaKaiYuan` / `ZhiXieYunShu(Zhang)`，未自批自合。
- 分层就绪 `implementation_ready=true / integration_ready=false / acceptance_ready=false`；仅交已验证的独立部分，T-B02 未 Done。
- 本次交接记录提交只补 source SHA/PR/真实状态，不修改已检查平台代码，不为包含记录自身无限提交。
