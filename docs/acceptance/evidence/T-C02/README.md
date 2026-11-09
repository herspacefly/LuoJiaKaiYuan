# T-C02 API 客户端、真实探针与证据

2026-11-09（Asia/Shanghai）。本轮在原 [PR #12](https://github.com/herspacefly/LuoJiaKaiYuan/pull/12) 接续；被测实现 SHA 为 `9229a63ad59867062eb97bb3b3e7660e73ef77e1`，B02 source 为 `f73cc879755ca3f502771d3b188ecd710b6e4693`。本机 AC-API 已完成，运行条件/复跑命令见[服务说明](../../../../services/integration/README.md)。本轮按[用户专项授权](user-authorization.md)由当前 AI 自检并自行合并，不冒签 B/D 人类批准或 GitHub Approve。

| 检查层级 | 实际结果与证据 | 范围 |
| --- | --- | --- |
| 单元/协议替身 | 44 项 PASS，退出 0；[protocol-tests.txt](protocol-tests.txt) | 内存响应、本机 HTTP 替身与资源安全检查，独立于真实验证 |
| 仓库名修复前反例 | [repository-name-red.txt](repository-name-red.txt)，1 项测试的 3 个子例 ERROR | 证实 `.github`、`.gitea`、`-demo` 被错误拒绝，随后修复；仅规范日志行尾空白 |
| 真实 Gitea API | [real-integration.json](real-integration.json)，PASS，退出 0 | B02 精确镜像的独立临时 Gitea28.3.0/PG17.11/Caddy2.11.9，非模拟 API |
| TLS/主机名 | 同真实报告，可信开发 CA 成功；无信任 CA 返回 TLS_VERIFICATION_FAILED | 显式公开 CA，不关闭验证、不安装系统信任 |
| 主实例边界 | [maintenance-check.txt](maintenance-check.txt)，退出 0 | 在原 B02 副本验证健康/TLS及仓库写路径403，内部 DB/Git/SSH无直出端口 |
| 静态交付 | [verification.json](verification.json)，PASS；[check_delivery.py](check_delivery.py) | AST/JSON/TOML/格式/链接/完整交接Schema、实际文件与被测提交绑定 |
| 作者技术自检与专项流程例外 | [review.md](review.md)、[授权](user-authorization.md) | 自检真实进行，具名 B/D 人工独立审批仍 NOT_RUN |
| 合并/清理 | [closeout.json](closeout.json) | 逐项记录真实远端状态和精确清理对象，不以计划冒充已执行 |

真实 baseline 的11项用例及撤销后1项全部 PASS：同一账号 read/write 凭证、4个仓库分页、2个PR分页、只读写入403、writer创建tag201、私库存在性正控200、匿名/非成员访问私库404、原专用令牌撤销前200/撤销后401。已知 ID 来自创建回执，不从被测分页反推。数据在分页期间保持静止。

reader scope 为 `read:user/read:repository/read:issue`，writer 仅将 repository 升为 write；没有 `all` 或管理员令牌。临时初始化另用账号所有者的 write:user/write:repository/write:issue 令牌，因为目标版本 `/user/repos` 同时要求 write:user；该初始化令牌在探针前撤销。正式客户端与探针不持有账号密码，也没有创建/撤销令牌接口。撤销由临时账号所有者调用正式 API 完成，后续探针仍使用同一原令牌字节。

故障证据为明确标注的真实 HTTPS 测试代理连接真实 Gitea：429→等待1秒→200；503→200；连续503、断线和超时各3次后失败；POST503只请求1次。失败是用例的预期结果，未转为业务放行。这证明受控代理限额及客户端行为，不证明主实例/原生 Gitea 已配置生产限流。

临时 Compose 只暴露随机回环 HTTPS 端口，Gitea/PG使用内部网络及独立卷；实际运行的镜像、健康、只读根、capabilities和网络已核查。只创建固定无害文本，不执行仓库代码、构建、CI、扫描或模型。测试资源及凭据已由工具精确清理，报告 cleanup=PASS；B02主实例和其卷/凭据保持可用。开发过程的失败和修复见[development-failures.json](development-failures.json)，没有删除或跳过测试。

当前交付为 C02 本机 API 范围 Done，`implementation_ready/integration_ready/acceptance_ready=true` 按本轮负责人自主完成/合并授权记录。独立 B/D 人类签署、跨机第二端、OAuth/Webhook、会话、完整五角色ACL、接收/最终ref、生产、CI/扫描/模型不在本次完成声明中；仍由对应任务实际验收。历史 `gate-check.json`、`initial-test-failure.txt` 保留为2026-11-08开发证据，不当作本轮真实结果。

复核命令（无需安装运行依赖；离线Schema检查使用环境已有jsonschema）：

首次clone或只获取默认分支时，先执行 `git fetch --no-tags origin refs/pull/12/head`，使原PR中的被测提交可读；后续 `check_delivery.py` 纯离线核对历史源文件摘要。源码对象缺失不能当作验证通过。PR已合并及分支清理后，该PR head仍可恢复，精确SHA见closeout.json。

```sh
PYTHONPATH=services/integration python3 -m unittest discover -s services/integration/tests -v
python3 docs/acceptance/evidence/T-C02/check_delivery.py
git diff --check
git diff --cached --check
```
