# D08 固定无害扫描环境

版本 `d08-fixed-secret-v1`。在B04已存在的同机专用daemon中，每作业创建全新容器/tmpfs，执行固定Gitleaks与固定D03数据，不执行仓库脚本/安装/hook。不接受用户快照、命令、镜像、规则、路径或任意workflow。真实状态见 [D08证据](../../docs/acceptance/evidence/T-D08/README.md)。

当前用户已授权D08配套、服务器实测及作者严格自查，不再等待B/C批准；[授权及评审例外](../../docs/acceptance/evidence/T-D08/configuration-authorization.md)不等于独立评审，不扩大到B08/C08/生产/未知上传。仅完成真实检查后才记录对应PASS。

## 源码与固定输入

- `prepare.py`：从已提交SHA逐字节验证源码；调用现有D03生成器核对固定清单，提取50条原生形状的精确对象闭包。另将D03 native blob/marker包装为固定D08派生历史/refs/tags及有界故障仪表；派生OID不冒称D03原始OID。未新增可执行样例。打包不运行Docker或扫描器。
- `Dockerfile.secret`：以B04锁定的官方Python镜像内容ID离线构建。仅COPY受控包，工具0555、输入root:0444，UID/GID65532，入口`python3 -I /opt/luojia/worker.py`，无镜像VOLUME。
- `worker.py`：仅允许清单case标识；读固定镜像内packet并验摘要，检查非root/只读根与输入/无前作业标记/四类网络拒绝/敏感路径不可访问；实际Gitleaks在私有临时目录单次扫描独立OID文本文件，输出先脱敏；不拼接不同对象、不采用仓库文件名。stdout限192KiB，原始日志丢弃。测试marker只在独立demo规则更新配置出现，正式七规则不变。
- `controller.py`：绑定源码/物理文件/包/工具/规则/镜像及作者自查记录，检查专用daemon和私有containerd。只提供固定case运行/恢复，不签发合并许可。完整报告校验包含输入/覆盖/规则/时效/原生rule预期，错误文本不写journal。
- `demo.py`：root控制面离线准备镜像、采集平台只读健康正控，实际扫描及取消/超时/清理故障注入、暂停/恢复、原B04重启回收与平台不变证据。

停止后tmpfs内容会消失，故不采用停止后copy-out该文件的方案；脱敏报告通过有界stdout，退出后控制器读取并校验。根/输入只读，不提供宿主卷/socket。参考Docker官方[tmpfs](https://docs.docker.com/engine/storage/tmpfs/)与[logs](https://docs.docker.com/reference/cli/docker/container/logs/)。

## 真实工具与测试替身

真实扫描依赖Gitleaks，工具已经封入镜像：`prepare_tool.py`准备固定版本字节，`prepare.py`验证锁定SHA256并写入构建上下文，`Dockerfile.secret`将其复制为`/usr/local/bin/gitleaks`。Python运行时来自固定基础镜像，scanner代码与规则也随镜像交付；容器扫描时无需临时下载工具或安装仓库依赖。

本地单元测试在`verified_tool_bytes()`边界使用明确不可执行的字节替身，只验证打包、协议和控制逻辑，不构建可用于真实扫描的镜像。真实打包不使用该测试入口，缺失或摘要错误的Gitleaks会拒绝；原生规则能力依靠专用容器中的真实扫描验证，不能由替身测试证明。当前已部署镜像与新合入打包修复的关系见[D08审查](../../docs/acceptance/evidence/T-D08/review.md#运行源码与修复的关系)。

## 共用生命周期与限额

B04配置文件、探针准入及原API不修改。D08复用B04的固定运行时、`/run/luojia-b04/controller.lock`、`/var/lib/luojia-b04-controller`的journal/audit/paused及精确owner/name/environment/job回收。`org.luojia.task=T-B04`表示既有执行池生命周期归属，`org.luojia.scan-task=T-D08`表示实际作业能力；同一owner/prefix使原B04启动恢复服务可清理D08孤儿，清理失败也能阻止原B04新作业，不另造互不协调的暂停目录。

作业：0.5CPU、256MiB内存及同额swap、64PIDs、nofile256、只读root、cap-drop ALL、NNP、默认seccomp、network none、无host PID/IPC/设备/挂载；`/job`8MiB与`/tmp`16MiB tmpfs均noexec/nosuid/nodev。正常异步墙钟120秒、push/incremental10秒，固定timeout探针2秒。原生扫描内部预算更严110/8秒；所有超限拒绝，不减少历史覆盖。daemon总量继续受B04的0.75CPU/1GiB/2GiB盘/并发1限制。

控制器在start前逐项核对实际inspect配置；worker动态证据与创建配置分别记录。没有进行恶意/逃逸/破坏性压力测试，不据此宣称完整AC-ISO或生产安全。

## 检查、准备与服务器运行

本地可信测试（显式工具/Docker替身），干净副本可直接运行，无需下载Gitleaks或准备`.local/tools`。打包测试仅在`verified_tool_bytes()`边界注入明确不可执行的字节替身，实际源码、固定输入、清单摘要和控制器检查照常运行；另测真实读取边界对缺失/损坏工具的拒绝。真实部署准备仍必须核对锁定二进制摘要：

```sh
python3 -m unittest discover -s infra/scanner/tests -v
PYTHONPATH=services/scanner python3 -m unittest discover -s services/scanner/tests -v
python3 -m unittest discover -s tests/regression/secret_scanning -v
python3 -m unittest discover -s infra/runner/tests -v
```

先提交源码，`python3 services/scanner/prepare_tool.py`准备锁定工具字节；从项目根执行 `python3 infra/scanner/prepare.py infra/scanner/.local/context`，已有目录拒绝覆盖。构建上下文私有且被Git忽略。复制当前源码文件及该上下文到专用D08项目目录，不能带凭据；先读服务器访问约定，用Workbench。

根控制面先保存明确源码SHA的真实作者自查JSON到`infra/scanner/.local/self-review.json`，字段为source_commit、review_mode=`author_self_check_user_authorized`、conclusion=`PASS_FOR_FIXED_DEMO`、实际检查清单、unresolved_findings=[]；不伪造独立批准。`demo.py prepare`核验该记录和源码，使用现有锁定基础镜像离线构建并记录真实镜像ID、目标网络和activation，不能以用户字符串代替绑定证据。

在授权服务器D08源码目录使用现有Python3.12（不是系统3.6）：

```sh
/home/herspacefly/luojia-venv/bin/python infra/scanner/demo.py prepare --report infra/scanner/.local/preparation.json
/home/herspacefly/luojia-venv/bin/python infra/scanner/demo.py suite --report infra/scanner/.local/real-suite.json
/home/herspacefly/luojia-venv/bin/python infra/scanner/controller.py recover
```

suite的清理失败为“真实容器+仅rm命令返回失败的明确控制面注入”，不冒称daemon实际宕机；随后验证共享暂停、回收、无残留与原B04新控制器接管孤儿。报告负例为实际报告的受控篡改副本，区分于真实扫描。平台只读发现限定B04已有B02项目，不修改平台实例或入口。
