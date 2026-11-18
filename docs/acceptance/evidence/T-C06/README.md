# T-C06 当前交付与证据

本轮实现及真实接口回归已交付，**尚未最终验收，不标 Done**。[Draft PR #38](https://github.com/herspacefly/LuoJiaKaiYuan/pull/38)，分支 `codex/T-C06-PYbCu-api-regression`；基线 `feaad04bc9fd19b14686b9600a55e15b31041886`（已包含 PR35/37 的 C08 受限结项）；真实运行源码 `a3c55c20e196ba74d506e753ba0e21d91c9190ba`。修复核心在 `1fe1912`，之后仅增加本任务 root/UID 适配和启动诊断，全部原报告逐文件绑定各自实际 SHA。

| 层次 | 实际结果 | 原件 |
| --- | --- | --- |
| C06 服务内反例 | 35 PASS；可信合成身份/时钟/报告，不冒充平台扫描 | [当前日志](unit.txt)、[修复前日志](before.txt) |
| 原模块回归 | 客户端44、C03 44、C04 75、C08 71、C09 49 PASS；各模块原有协议替身/本地 Git/TLS 分项保持原标签 | 各 `*-regression.txt` |
| 原生 Gitea API | 11 项 baseline、真实专用 Token 撤销、分页、scope、私库隔离 PASS；另有 6 个受控 HTTPS 故障代理场景 | [API 原件](api-native.json) |
| C08 原生身份/组合 | 93 项临时 Gitea/PostgreSQL/OAuth/HTTPS/迁移/审批绑定与撤权 PASS；固定协议报告不是本次扫描/CI | [原件](auth-native.json) |
| C09 原生与新增请求 | 原 136 项加 16 项 C06 输入/CSRF/头/上限检查，共 152 PASS；原 Web/raw/archive/API/Git HTTP/SSH 限制与 ACL 恢复检查保留 | [原件](abuse-native.json) |
| 启动失败 | API 首两次在 probe 前启动失败并清理；未修改失败原件。root 文件归属适配已加入，第三轮三模式串行全部通过。旧报告没有 PG 全日志，不能唯一断言前两次的全部底层原因 | [第一次](api-first-failure.json)、[第二次](api-second-failure.json)、[第三轮执行](execution.json) |
| 环境后查 | 原三服务 healthy、专用 daemon 作业 0、源树无改动；各测试栈清理 PASS | [后查](postflight.json) |
| 历史运行字节拒绝 | C08 历史验收校验拒绝本分支新 ledger.py 字节，符合旧环境/证据不能重放的要求；不是新 C08 验收通过 | [拒绝输出](historical-byte-refusal.txt)、[运行版本变化](runtime-transition.json) |
| 作者/独立评审 | 作者自查完成；当前运行版本接收、C08 证据重基线和非作者评审 pending | [自查](author-review.md)、三份交接 |

## 覆盖对应

- AC-API：分页重复/丢失/权限变化、scope、Token 撤销、错误脱敏、重试上限和 POST 不重试；超时/断线/503/429 是明确受控 HTTPS 故障代理，不宣称 Gitea 原生或现役限流已部署。
- AC-PLATFORM / SC-34–37：对象级 ACL、旧身份、无权工单、伪身份头与 worker peer、CSRF、报告/UI XSS、SQL/shell/路径特殊字符、SSRF URL/分页 Link、签名重放、受信结果/容器绑定、销毁失败冒充成功、请求/资源上限与依赖故障。命令/SQL 字符串只作为文本，不执行恶意 payload。
- AC-AUTH：完整任务/报告/候选/合并请求每次核对仓库 ACL；C09 原举报者仅最小 `id/status/created_at` 是契约保留的受理权，测试修正了错误的 404 预期，未放宽权限。身份撤销/不可用仍拒绝。
- AC-GATE：本任务增加不可信状态/容器自报、错误环境、旧候选/代次、默认无 adapter 拒绝的合成反例，并重跑 C08 71 项。原 C08 staging 结项是已集成前置；没有把其旧源码报告算成本次新字节的全流水线授权。
- AC-ABUSE：原 C09 真实入口/申诉恢复与分权流程保留并重跑；新增重复 JSON/未配对字符/溢出数字/伪角色/URL/CSRF/上限请求。无长期数据或人工处置签名。

## 命令与结果

本地用已按 C08/C06 哈希锁补齐的 `services/integration/.local/c08-venv/bin/python`，设置 `PYTHONDONTWRITEBYTECODE=1` 和 README 中的 PYTHONPATH。执行 `-m unittest discover -s services/integration/c06/tests -v`，以及客户端和 C03/C04/C08/C09 各自 tests 目录的原命令。35 项及 44/44/75/71/49 项均退出 0；语法、敏感模式与差异空白检查通过。

真实由 Workbench 执行本次独立 `/tmp/luojia-c06-1fe1912` 导出：从本地 bundle 快进到受测 SHA，独立 `.venv` 用 `pip install --require-hashes -r services/integration/c06/requirements.lock` 安装。三个模式各自创建新栈/账号/凭据，均没有目标 URL 或长期 Token 参数：

```bash
.venv/bin/python services/integration/c06/verify_real.py --mode auth --allow-disposable-write --report /tmp/c06-auth-r3.json
.venv/bin/python services/integration/c06/verify_real.py --mode abuse --allow-disposable-write --report /tmp/c06-abuse-r3.json
.venv/bin/python services/integration/c06/verify_real.py --mode api --allow-disposable-write --report /tmp/c06-api-r3.json
```

第三轮三命令均实际退出 0。先处理独立 auth/abuse，再采集 API 全服务启动诊断，没有无限重复相同失败。权限适配只 chown 本次新建 app.ini/secrets 为 B02 实际 UID1000；文件 mode 和容器资源/网络/隔离门槛不变，未修改 B 的运行配置。诊断增强仅扩大本服务测试脚本的失败日志收集，不替换被测应用。

本任务未重跑任意代码/生产平台、商业模型、全语言/全生态或完整产品测试，这些不作为本轮待办。当前必须补齐的事项是：非作者审查新解析代码和本轮证据，并明确接收/重基线这三处新运行字节。旧 C08 closeout 的原摘要不改写，分支在此之前保持 Draft。
