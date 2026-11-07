# T-C01 W1 静态证据

本轮对象：`c01-contract-v1-draft.1`。仅 [接口草稿](../../../contracts/v1-draft/README.md)、Schema/示例和离线静态检查；无安装运行依赖、服务启动、真实 OAuth/ACL/Webhook/队列/扫描/CI/模型/最终 ref 操作。

在仓库根运行（使用环境已有 `jsonschema`，本次不安装）：

```bash
python3 docs/acceptance/evidence/T-C01/check_static.py --self-test --report docs/acceptance/evidence/T-C01/static-report.json
git diff --check
git diff --cached --check
```

若缺 jsonschema，导入失败即检查失败，不自动安装或回退到只做 JSON parse。检查器只读合成 JSON 和项目文档，仅运行 `git rev-parse HEAD` 获取证据 SHA；不启动应用、不联网、不执行目标仓库的脚本或测试。

- Schema 自校验、所有索引示例结构/UTC/本地关联校验；字段反例在 [negative-cases.json](negative-cases.json)。反例包含越界 profile、伪身份字段、路径、错误码、重试上限、日期/有效期、旧任务关联与 partial/stale 假 pass。
- OpenAPI 限定检查：9 个操作的身份、路径参数、用户写 CSRF/幂等头、POST body、错误契约、本地 Schema 引用及全部内嵌请求响应示例。不是完整第三方 OAS validator；未安装的检查记 NOT_RUN。
- 严格 UTC 使用 Python 日历校验，避免当前 jsonschema 的可选格式依赖缺失时错误接受 2 月 30 日。
- 8 个检查器故障注入：重复键、NaN、断引用、空认证、缺 CSRF、假冻结、重复 operationId、缺必填字段；必须逐一被拒绝。
- 5 个合成 HMAC 向量：正确原始 body、伪签名、字节变化、错误前缀、空签名。仅验证原语和协议示例，不代表真实 HTTP 验签服务已实现。
- [design-cases.json](design-cases.json) 的 40 个成功/越权/重放/重复/租约/故障/竞态/资源场景只是预期，actual 全为 NOT_RUN。没有把人工列出的预期算作实际 HTTP 测试 PASS。

机器结果输出 `static-report.json`；退出 0 才是本轮静态通过。报告含 Python/jsonschema 版本、被核对提交、文件摘要、统计和未运行层。未提交的工作区内容由文件摘要指明；交接 source_commit 在提交后更新，不为了记录自身 SHA 无限提交。

负责人完成范围见 [user-confirmation.md](user-confirmation.md)；[交接](../../../planning/ai-handoffs/T-C01/handoff.json)保留 B/D pending、接口未冻结和真实运行解除项。资源配置是假设，B01 已对齐文档值、D01 仍待反馈，不把官方协议支持当作项目实现。
