# D08 → B/C 可审查配置与接口方案（未激活）

2026-11-14。基线 `9e0d0819e98bf2b8bce151d2a332c1178ab8870e`；不修改 B/C 目录，不把本方案当授权或运行证据。

## B 的具体配置与文件

现有 `infra/scanner/isolation-profile.json` 明确 `contract_only_not_executable`，`infra/runner/admission-policy.json` 只批准 `probe.py`。不能借已有 B04 PASS 为扫描作业放行。

拟由 B 维护、D AI 实施并交 B/C 与非作者安全评审的文件清单：

| 文件 | 具体改动与理由 |
| --- | --- |
| `infra/scanner/Dockerfile.secret`（新） | 固定 B04 现有基础镜像内容 ID，镜像内复制已验 SHA256 的 Gitleaks 8.30.1、Python adapter、固定规则；不运行仓库依赖。构建在受控准备阶段，作业断网。 |
| `infra/scanner/isolation-profile.json` | 增加独立 `d08-fixed-secret-v1` profile，保持任意上传关闭；绑定镜像 digest、adapter 源码 SHA/树摘要、profile SHA、fixture/refs/objects 摘要及独立评审记录；缺一拒绝。 |
| `infra/scanner/controller.py` / `tests/test_controller.py`（新） | 使用 B04 专用运行时身份/锁/journal/暂停和精确回收机制，不能绕开其准入去平台 daemon。创建→复制输入→核对→启动→复制报告→销毁→残留核对。覆盖故障、取消、超时、OOM、复制/清理失败和重启。 |
| `infra/scanner/README.md` | 记录固定 demo profile 的准备/运行/回收命令及独立评审和实测准入。 |

如复用 B04 生命周期必须改 `infra/runner/lifecycle.py`/`admission.py`，先由 B 确认具体扩展接口，D 不直接改通用探针 API 或扩大其准入；优先在 scanner 控制器中复用现有身份/锁/回收原语。未有跨目录授权时这些文件均不写入。

容器候选预算取 B04 更严限制：并发1、0.5 CPU、256MiB内存、64 PIDs、只读root、UID/GID65532、cap-drop ALL、NNP、默认seccomp、network none；`/tmp` 16MiB tmpfs、`/out` 2MiB tmpfs，均noexec/nosuid/nodev。输入为容器内root拥有0400的单文件 `/input/snapshot.json`，工作用户只读；控制器在启动前 copy，不挂宿主路径/平台卷/socket。输出只写 `/out/report.json`，作业停止后控制器有界读取并校验再销毁。CPU/RSS/磁盘/总时限的有效值及镜像空间占用需 B 在实际2GiB执行盘上核实，不能继承D01的2GiB单扫描假设。

D08 adapter 更严本地预算：8MiB wire、4MiB解码对象、单对象1MiB、5000对象、128 refs、20000遍历边、1000发现、接收/增量10秒总时限。每对象调用stdin工具，历史大时会超时并拒绝，不隐式跳过；不是平台100MiB blob门禁的阈值变更。异步可由受审控制器采用更长时限（上限120秒），不可让用户请求提高预算。

工具发布包与二进制的官方校验和可在准备阶段锁定；profile含7规则，无全局或规则内allowlist、不继承默认规则。镜像/二进制摘要未完成前保持NOT_ACTIVATED。真实命令的 `--help`、JSON空报告与退出码、stdin跨行行为必须在专用容器内核实；不能在宿主偷跑后算AC-ISO。

## C 的最小对象与故障协议

接口为本服务库函数，不新增公网HTTP接口或凭据系统。`d08-objects-v1` 输入只有 `version/instance_id/repository_id/refs/objects`；refs为权威初态，objects为OID→`{type,data(base64)}`。由可信控制器从限定quarantine/只读源提取完整闭包，先做Git原生完整性验证，不传宿主路径、URL、shell、仓库配置环境或Token。包体摘要不能自证身份；调用方还需现有认证/ACL、任务分配及固定fixture准入。

更新整组 `{ref,old_oid,new_oid}`；全零OID表示新建/删除，旧值不符/重复ref/缺对象拒绝。只允许 `refs/heads/` 与 `refs/tags/`。普通分支必须指向commit；tag可直接或经附注tag指向commit/tree/blob，均遍历。初扫、rules、reconcile扫整个refs集合；push/incremental扫更新后refs的全部祖先，保守重扫旧祖先，避免跨ref引入与中间提交绕过。不消费由用户提供的“已清洁”缓存。规则变更调用rules重扫，旧profile报告立即失效；定时触发/持久队列归C，不在D08中实现。

输出 `d08-secret-report-v1`：执行status、coverage、verdict独立；绑定snapshot/updates/mode/profile摘要、root OIDs、covered_objects、tool version、UTC生成/24h到期与result_digest。发现仅保留固定rule ID、对象OID/类型、起止行、路径定位摘要、稳定脱敏fingerprint；不保留Secret/Match/原始路径/ref/作者/工具日志。路径定位摘要为SHA256(tree_oid + NUL + entry_name)，由C在授权对象视图中映射真实路径，避免含秘密的文件名进入报告。

`pass`只表示指定refs的此secret profile未发现；二进制/未知编码、symlink/gitlink、归档等记未覆盖且unknown，不能作完整安全结论。任何缺规则、对象/摘要错、资源/工具/超时/报告故障返回failed/partial/unknown，整组拒绝；绝不以最终工作树零发现断言全历史清洁。不遍历已清理的不可达对象，不联网验证或自动撤销密钥。

报告没有签名或放行能力，`authorization=NOT_A_PERMIT`。C必须验证真实生产者身份、任务/nonce、实例/库/输入/候选/策略与profile、时效、覆盖和可信清理回执；缺失、来源不可信、失败、过期均拒绝。`cleanup=NOT_VERIFIED_BY_ADAPTER`不得被作业报告自改为可信PASS；控制器外置生成清理结果。B08保留Gitea原有hook，独立薄适配消费拒绝/错误；本任务不直接安装平台hook或声称正式refs已受保护。

## 本轮真实检查清单

B专用profile与独立评审准入后：D03的50条原生规则形状及ignore正例、历史中间提交删除/重命名/跨ref/tag/混合批次，首扫/增量/规则重扫/漏事件对账；缺规则、错误报告、故障、超时/超限分别验证；每轮记录readonly、无hook执行、网络/资源/清理与下一轮无残留。接收正式refs原子拒绝仍需B08接线的真实集成，不能用本地对象计划代填。当前这些真实扫描检查均NOT_RUN。
