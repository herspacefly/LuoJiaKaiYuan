# T-A06 非作者技术复核

2026-11-15（Asia/Shanghai）。评审者：独立 agent `/root/final_review`；没有参与被审代码实现，仅只读检查并运行本地合成测试。本记录不是 B/C/D 人类签署、GitHub Approve 或真实服务独立复跑。

**限定结论：APPROVED，仅针对下表绑定的演示驱动、证据核验器、采集器与复现补丁源码。T-A06 真实集成/验收不因此通过，现有 CI 和 D02 失败仍须保留并解决。**

## 先前修改要求与复核结果

首次复核独立运行 60 项测试通过，但结论为 `CHANGES_REQUESTED`：

1. 采集器直到执行结束后才核对 B04/B05 readiness、非作者技术复核和受审材料。纯合成复现中，即使前置明确拒绝，仍先发生两次远端命令调用。
2. Workbench CLI 的非零/超时退出与远端命令退出码混用；Python `TimeoutExpired` 之外的 CLI 超时仍可能继续向同一远端会话发送命令。
3. 记录收尾须明确区分本次 D02 失败、C03 尚未执行和依赖历史覆盖；当时 `handoff.json` 尚不存在。

本次修订复核确认：

- `collect_inner()` 首先核对固定清单及 B04/B05 前置，失败时不调用 `observe()` 或任何远端操作。新增反例验证两者调用均为 0。
- 每个远端调用使用本次随机结束标记，只有 CLI 成功且收到完整标记才解析远端退出码。CLI 非零、缺标记或 Python 超时均保留远端可能仍在运行的未知状态，拒绝后续采集/事后会话复用；新增反例实际覆盖这些路径。该标记仅用于确认本次命令完成，不是可信结果签名。
- 原初审的 daemon/containerd/数据根、完整三个平台身份、限额/挂载/余量核对、报告内容拒绝假绿及持久失败收据均已保留。
- 新建交接当前明确 `integration_ready=false`、`acceptance_ready=false`，实际失败没有改为 PASS。README、PROGRESS、BLOCKED 仍由主任务在服务器结果取回后同步，本源码批准不提前批准尚未生成的结果或后续文字。

## 本次独立检查

```bash
python3 -m unittest discover -s docs/acceptance/evidence/T-A06 -p 'test_*.py' -v
git diff --check
```

实际结果：**64 项本地单元/合成对抗测试 PASS，退出 0；`git diff --check` 退出 0。** 其中采集器 10 项、CI 核验 29 项、核心驱动 18 项、队列补丁合成复现 7 项。没有连接服务器、运行容器、修改 B 文件、调用扫描器或模型。

核验器保持原生执行结果、清理、最终策略分离；归档核验 PASS 不记本次 CI 运行；缺失/过期/覆盖不足/来源不一致均拒绝。本次检查到的原始材料为 B03/C02 当次 PASS、D02 当次 FAIL，以及 CI 五场景加两准入反例之后 PR 排队断言失败；不能用已有任务历史 PASS 替代这些事实。CI secret/SAST/SCA/恶意包/AI 仍为 NOT_RUN，可信合并仍不通过。

## 被审源码绑定

评审时 Git HEAD 为 `58f40fa71228beaed116fff6d4c1cb6f79a1a832`；新增采集器等文件当时尚未提交，所以下列 SHA-256 是本次修订的精确绑定，不能声称该 HEAD 已包含全部修订。提交/推送前应比较暂存字节与下表；相关字节变化后重审受影响部分。

| 文件 | SHA-256 |
| --- | --- |
| `core_demo.py` | `40c5c10b8b3e1eec984159bf4f71e641eb16fa268ef8ee3b07d638a5f16bc087` |
| `ci_demo.py` | `5e24b34aeb5bbc9700d222e6486beb828af9bd74329c069247194ce82c907274` |
| `collect_ci.py` | `a9315f6840dba872c779f61d7bfb5bcf8cbf8329bf6dd085dc1027feaa67adda` |
| `test_core_demo.py` | `cad4ec96ba90a58b4f2b4fd8719e012342410df33c2ef930b480fb3f636215ac` |
| `test_ci_demo.py` | `f13972d9f1c8b6dbd38e7fdb32eca847cb569e535baf858046b2cdb6df02aaef` |
| `test_collect_ci.py` | `292e8485109d968419a0c9d5b14cb4a14c502d907aae85f7b0831dc91295854e` |
| `test_b05_queue.py` | `1432e35048d7d722e2a672f3585e284fd0a46871e976fa6bba7c2fed47a694d5` |
| `coordination.patch` | `749ad4c893d3cc98bddaa3e67e187395bfc91f6ba97026d5e800b147b13bfa0a` |
| `approved-fixtures.json` | `e2a31974e7316c55ab7391132f263e2757bdbbe7a3067a2decb87a7c795c219c` |

补丁只在临时副本内通过合成复现。现场失败未记录排队断言当时匹配数量/状态，尚不能据此确定全部现场根因；B 负责文件的应用/部署仍需真实授权与完整复跑，本记录不扩大授权。

## 后续静态与材料一致性补查

仍未连接服务。新增 `check_delivery.py` 已只读检查：解析本任务 Python/JSON、检查文本/链接、验证 handoff Schema/产物/证据、对比上述 9 份源码摘要并确认当前失败仍可见，最后仅执行 `git apply --check`。没有启动或变更运行门禁，没有把静态 PASS 当真实服务通过。独立运行 `python3 docs/acceptance/evidence/T-A06/check_delivery.py` 退出 0，结果明确为 `kind=document`、`real_integration=FAIL_SEE_RUN_REPORTS`。本次检查器 SHA-256 为 `6ad1a4de7e3d5e7af32425696bd1015e6c813e0471ec19ab1b2d2a89cf371a5d`。

新增服务器材料已到位：`collection.json` 中 3 份传输文件摘要及汇总中的 2 份套件摘要逐一匹配；C03 的 53 条 case 全部 PASS、cleanup PASS、original_containers_preserved=true；D02 在 startup 阶段 FAIL、cleanup PASS，没有声称跑完权限格。本机 B03/C02 成功、本机 D02 的匿名公开内容 GET=500、CI 后续 PR 排队断言失败继续保留。当前环境材料用 `validate_observation()` 离线复核通过，这只确认所保存观测符合检查器，不是评审者自己访问服务器。

`cleanup-observation.json` 记录的本机 3 个及服务器 2 个本任务 project 的容器/网络/卷查询均为空，专属私有诊断目录明确保留；不将目录保留说成凭据现场已全部删除。现有 README/PROGRESS/BLOCKED/handoff 保持分项结果、integration_ready=false、acceptance_ready=false 与未结项；收尾须将 README 中尚称源码最终复核“待取得”的旧句同步为本记录的限定批准，不能扩大到真实失败或人类领域验收。

收尾补丁仅将两行空白 context 的单空格去掉。通过重新补回这两空格重建旧文件，SHA-256 与先前绑定完全一致，确认没有逻辑变化；已更新上表为新摘要。独立重跑 7 项队列合成复现和 `git apply --check` 均通过，其他 8 份源码绑定未变。上述补查不改变限定源码批准，也不将本任务标 Done。
