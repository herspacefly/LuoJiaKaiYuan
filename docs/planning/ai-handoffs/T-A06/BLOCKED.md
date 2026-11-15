# T-A06 阻塞

开发：无资源阻塞；驱动、检查清单、复现补丁、64项本地测试和限定源码非作者复核已交付。

- **验收 / CI**：本次五执行场景和两准入反例之后，PR场景的精确候选排队断言失败。B维护 `infra/runner/actions_suite.py`；已交 `docs/acceptance/evidence/T-A06/coordination.patch` 与7项合成复现。现场未记录匹配数量/状态，不能断言全部根因。解除：A/B确认跨目录修改授权后由AI应用、补实际诊断并重跑六场景+两反例。当前授权问题待答，未应用/部署补丁，不把未回复当同意。
- **联调 / D02**：本机 `api-public-anonymous-read` 的公开README contents GET=500；服务器root首次运行临时PostgreSQL在启动阶段退出1，未运行权限格。B03临时fixture生成文件为操作者0600、容器UID1000，root场景有所有权差异；无原服务错误日志不能将推断当完整根因。D对接 `tests/integration/permissions/{run.py,matrix.py}`、B对接 `infra/platform/verify_collaboration.py`。解除：用受控诊断查明错误与所有权准备要求，授权范围内修复后复验174项，不放宽预期HTTP状态或减少覆盖。
- **验收 / 领域评审**：非作者agent已批准精确字节的T-A06驱动/采集器源码，但未独立复跑真实平台，未冒签B/C/D人类或GitHub Approve。真实失败解决并给相关角色评审后才能结项。

可继续：保存现有B03/C02/C03成功与CI/D02失败的真实报告、Draft PR和三份交接；修复由AI继续承担。当前原平台和执行池健康，临时服务及身份已清理。任务专属源码/私有诊断目录暂保留作缺陷复核，不清理其他任务或平台数据。

C07完整可信合并仍NO_GO；扫描/AI在本演示链路NOT_RUN。生产、任意不可信代码、额外执行后端和危险实验不在本轮完成条件或阻塞清单。
