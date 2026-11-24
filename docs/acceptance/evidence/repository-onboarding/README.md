# 仓库创建与迁移功能验证

日期：2026-11-24（Asia/Shanghai）。基线 `1c767fe756a7c8ed703ca38e1704f83166f35243`，独立分支 `codex/repository-onboarding-PYbCu`。本轮只读连接 ECS 核对实例、配置和挂载；未部署、重启、修改账号、网络或生产数据。

实现与操作范围见[维护说明](../../../../infra/platform/repository-onboarding.md)。2026-11-24 后续作者自测补齐 PostgreSQL 与真实 Chromium，33 项组合检查通过；具体范围、复跑命令和失败诊断见[作者自测](author-selftest-2026-11-24/README.md)。随后用户授权接续现役部署，HTTPS 浏览器 10 项、API/Git 16 项检查通过，临时数据清理完成，详见[现役部署记录](live-deployment-2026-11-24/README.md)。下表保留首轮验证范围。

创建、鉴权、CSRF、重名及迁移任务复用原生 Gitea；本轮自动校验为输入/权限/迁移错误及 Git 完整性，不能当作三类安全扫描或完整上线验收。

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 修改前平台单元/协议检查 | 152 项，3 个既有错误、12 跳过；开放配置与旧 B03 渲染器不匹配 | [原始输出](baseline-tests.txt) |
| 修改后平台单元/协议检查 | 160 项，148 通过、12 个需 root 的跨 UID 用例跳过 | [原始输出](unit-tests.txt) |
| DOM 页面逻辑 | jsdom 26.1.0，5 项通过；不是完整浏览器端到端测试 | [原始输出](ui-tests.txt) |
| 实际 Compose 配置渲染 | 模型验证、两项只读 UI 文件挂载、Gitea 出站与数据库内部网络通过；没有启动服务 | [脱敏结果](compose.json) |
| 真实 Gitea 集成 | 锁定 28.3.0 rootless、独立临时 SQLite、普通账号及公网 GitHub 来源；22 项通过，临时容器清理成功 | [最终报告](real-final.json) |
| Python 编译、JavaScript 语法、Git whitespace | 本轮执行通过 | 命令如下 |
| 首轮未覆盖的 PostgreSQL、原生浏览器迁移队列、私有 GitHub Token、secret/SAST/SCA 发布门禁 | NOT_RUN / 未接线 | 不用本轮 API/DOM 测试替代这些验收 |

真实检查涵盖：显式零上限拒绝、经官方 API 移除账号覆盖、普通账号连续创建七个非空私库、重名/匿名/越权拒绝、公共 GitHub 迁移、`git fsck --full --strict`、源/目标全部分支和标签 OID 一致、回环来源拒绝、不存在的来源返回失败且无导入代码、原生页面加载 custom footer/脚本，以及 Gitea 专用 Git home 中的 fetch 完整性配置。没有执行远程仓库的脚本、安装、构建或测试；没有运行任何 CI 或模型调用。

首次 [attempt-1](real-attempt-1.json) 错误要求原生同步 API 在源不存在时删除占位仓库。实测原生 API 可以留下空占位，因此没有给探针增加删库来伪造行为；后续准确断言迁移返回失败且目标没有导入代码，并将原生行为写入维护说明。[attempt-2](real-attempt-2.json) 已通过功能检查，但用容器 shell 的 HOME 查全局 Git 配置失败；Gitea 使用独立 Git home，随后改为查询该实际配置。[attempt-3](real-attempt-3.json) 全部通过，最后新增证据文件独占创建和源码摘要绑定后重新运行生成 `real-final.json`。失败记录不改写为成功。

可复跑命令（从仓库根目录执行）：

```bash
python3 -m unittest discover -s infra/platform -p 'test_*.py'
NODE_PATH=infra/platform/.local/repository-ui-test/node_modules \
  node --test infra/platform/test_repository_ui.cjs
node --check infra/platform/gitea-custom/public/assets/luojia-repositories.js
python3 -m py_compile infra/platform/repository_onboarding.py infra/platform/verify_repository_onboarding.py
python3 infra/platform/verify_repository_onboarding.py --report /tmp/new-onboarding-report.json
git diff --check
```

测试开发依赖安装命令在维护说明中；不进入平台运行依赖。真实探针报告必须选择新路径，避免覆盖既有证据。用户本次要求由本人承担审核，非作者人工审批不作为本次作者自测前置。服务器已完成本功能的现役部署与对应验收；任意用户输入的完整安全接线仍未完成，不声明整个安全基线已通过。B03/SSH 探针排除新增 UI 文件挂载；B03 显式保留原来关闭迁移/自动化的独立验收边界，本轮只复跑其离线渲染与协议检查，不复用历史真实演练结果。
