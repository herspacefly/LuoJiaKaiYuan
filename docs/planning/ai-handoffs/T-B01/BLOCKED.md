# T-B01 阻塞与待确认

- **develop：无。** 本轮 W1 草稿、Schema/示例与静态检查可独立完成；不等待 C/D 最终稿，不将运行资源缺失写成整个设计受阻。
- **accept：独立评审未取得。** A/C/D 对固定 SHA 按 [协调稿](../../../acceptance/evidence/T-B01/review-draft.md)记录真实意见；作者 AI 不冒签。A03 对核心版本、资源、RPO/RTO 的确认另列待决策，不当作已完成。
- **后续 integrate：部署锁不完整。** Runner 5.0.0 官方精确 tag 许可入口返回 404（B01-S23）；B/D 后续核实原始发布许可，不从旧 act_runner 推断。镜像 manifest/架构摘要、SBOM/发行包声明、安全与配对实验均未验证，缺失不准部署。Moby 精确 tag LICENSE 404 已改用默认分支核顶层许可，精确发行包仍待复核。
- **后续 integrate：无已验证运行环境。** 本次 Docker CLI/Compose 退出 1；Engine/独立执行节点/数据盘/测试实例 NOT_RUN。B 在 A03/A05 通过后的实施任务恢复工具并提供隔离资源；T-B01 不启服务。C/D 可继续设计，动态实验 E01–E15 等 B02/B04 等前置实际满足后再跑。
- **跨目录协调：A 维护的 backlog 仍把历史 Engine 成功写作当前。** 已给出 [可应用补丁](../../../acceptance/evidence/T-B01/coordination.patch)，未应用到共享文件；A 审核后用 `git apply --unidiff-zero docs/acceptance/evidence/T-B01/coordination.patch`，应只替换现场状态行。复现/待确认文件清单见证据 README。
- **remote：无。** 设计提交 a36afca59afe55641e5072456805fbd002d618ff 已正常推至本任务分支，[PR #5](https://github.com/herspacefly/LuoJiaKaiYuan/pull/5) 为真实 Draft，目标 ZhiXieYunShu(Zhang)，未合并；最终交接元数据按同分支正常续推。

真实运行条件不是本轮 W1 最终验收的新增前置；它们仅阻塞后续部署/联调。W1 的最终人工评审仍 pending。
