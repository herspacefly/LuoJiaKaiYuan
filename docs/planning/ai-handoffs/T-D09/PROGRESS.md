# T-D09 进度

1. 目标：D / 汪梦琪（JJLR7），只做单服务器固定受审无害输入的 T-D09。
2. 当前分支 `codex/T-D09-JJLR7-security-bypass`；origin fetch/push均为唯一协作库。
3. 原基线 feaad04；已merge公共基线9d7af1b，不重写历史；保留用户c.md/d.md改动。
4. 当前授权覆盖直接相关B/C最小修复；仅修改两个C08文件，无接口字段或数据库迁移。
5. 顺序：本地组合→真实临时举报/ACL→资源合格后的门禁两套件→非作者独立评审。
6. 本地源码db3c514：32例/70条观察PASS；C08修复服务内71例PASS。
7. 真实源码2eb1289：举报/ACL 136项PASS、资源销毁PASS、原平台保持；消费源码字节已核对。
8. 门禁真实复验NOT_RUN：专用盘约230MiB，低于既有256MiB前置；不清共享资源、不降阈值。
9. 独立评审未取得；保持Draft/未Done，作者不代签不自合。

## 2026-11-19 实现与复现

- 核对开发A05/D01/C01、联调C08/D02/D04/C09及B08/D05/D08版本；依赖快照见T-D09/dependencies.json。
- 使用现有锁建立独立`.local/d09-venv`，不改共享依赖。初版Git路径解码失败已改为NUL分隔，原失败保留。
- 初版28例发现D09-16：四个任务复用同一容器ID仍可取得合并许可；原提交e69cb7c及identity-reproduction.json保留。
- 当前用户明确授权后，应用native.py/test_native.py补丁；拒绝RUNTIME_IDENTITY_REUSED，无许可。补充使用时发现复用、非成功状态矩阵和有界双线程真实Git竞态；没有删测试、改通过判据。
- db3c514增加服务错误/HTTP/ref实际观察和证据核对；32例全通过，70条脱敏观察。源码改动及授权见authorization.md。

## 2026-11-19 真实检查与交付

- Workbench在指定实例只读核对身份、原平台、活动验证器及执行池；远端系统Python较旧，后续采用已交接Python3.12。
- 上传2eb1289 bundle，在root私有干净/tmp导出按C08哈希锁安装独立检查依赖。仅运行项目现有一次性固定样例工具，不修改现役平台。
- `run_real.py --suite moderation`实际136项PASS；OAuth/ACL/限制/恢复、Web/raw/archive/API/Git HTTP/SSH拒绝保留原件，C04报告内容仍明确合成。
- 真实fixture容器/卷/网络/身份目录已销毁；原平台三个容器保持、专用池空。控制源码与venv保留供缺失gate检查接续，私有原始日志不提交。
- gate-confirmed / gate-unknown在执行前因241233920 < 268435456 bytes记NOT_RUN。原失败、清理、未运行范围分开，不用历史PASS填本轮。
- 离线交付检查PASS，含4类损坏材料拒绝；不签验收或独立评审。证据入口：`docs/acceptance/evidence/T-D09/README.md`。
- 待B供资源条件、A协调非作者评审后，由本任务AI继续同一分支/PR；无成员补代码事项。

## 发布记录

- 原任务分支正常推送，2026-11-19 已建真实 Draft [PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41)，目标为公共默认分支；未自批、自合或标Done。
- 本地受测源码仍db3c514，真实源码仍2eb1289；后续提交只整理证据、交接及PR地址。
- 最终待办仍为执行空间前置后的两套真实门禁回放和非作者独立评审，详见BLOCKED.md。
