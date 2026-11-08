# T-D03 进度

## 开工理解（2026-11-08）

1. 仅交付项目自建无害输入、生成器、固定 SHA/摘要、逐例预期和可执行校验。
2. 已从 origin 同步基线 bb40e0a；A05 PR #11、D01 PR #7/#8 已合入，开发条件满足。
3. 按 D01 d01-fixtures-v0.1-draft 物化秘密、历史、SAST 与依赖替身；不修改前序设计。
4. 补充多 ref/tag、100 MiB 实体对象、伪报告及路径/安装探针数据。
5. 生成 bare 仓库，不 checkout、不 import 样例、不安装样例依赖、不运行真实扫描。
6. 只写 tests/fixtures、T-D03 交接与证据目录；不用外部运行依赖。
7. 验证确定性、对象完整性、逐例数据及篡改拒绝；实际运行与替身结果分开。
8. 最终独立评审仍待取得；扫描/动态探针需 B04，不以本地成功代替。

## 实现与本地验证

- 已完成 `tests/fixtures/luojia_safe/`：bare 对象生成/完整验证、固定清单、逐例目录、17 项单元检查、文档/Schema 检查与既有检查依赖锁；未改其他成员模块或共享契约。
- 固定输入：D01 原三提交/20 blob、7 组 SAST 修复对、7 类原生形状（含 OpenAI 新格式）、真实100MiB三边界、多ref/tag/删除/旧OID、SCA/情报/报告/路径和执行探针数据；不 checkout 或执行。
- 首轮15项通过后补齐 CLI、FIFO、OpenAI 新格式、报告对照与结构反例；17项单元及十条报告Schema正反例、本任务链接/完整handoff检查已通过。最终修订补实 rename 父关系和精确到期边界后复验；精确命令见 verification.md，原生扫描/平台/CI/动态探针全部 NOT_RUN。
- 无新装运行依赖；生成器/单元只需stdlib+Git，文档检查复用本机已有jsonschema，精确版本单独锁定。不沿用A05自审自批授权，非作者审阅仍pending。
- 临时产物由TemporaryDirectory清理；保留脱敏unit-output.txt、static-report.json与固定OID/摘要。无实际凭据，无外部包/载荷下载，无socket/特权或外网执行。
