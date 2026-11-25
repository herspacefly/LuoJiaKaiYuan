# LFS 第一轮限时实施记录

工作窗口：2026-11-25 11:18:23–11:30:23（Asia/Shanghai），用户要求 12 分钟后停止。目标为 LFS-01 线上只读盘点和 LFS-02 本地隔离能力实验，生产配置未修改。

## 已取得的结果

- Workbench v1.0.4 成功只读连接指定实例；[脱敏盘点](server-readonly.json)记录 Gitea 28.3.0、三个健康服务、LFS 关闭、数据挂载、磁盘可用约 20 GiB、可用内存 2714 MiB。
- 当前 `ROOT_URL=https://localhost:18443/`；是否影响外部 LFS action/discovery 需要后续真实客户端验证，当前不直接改配置。
- 本机 Docker Desktop 已启动，使用缓存的项目锁定 Gitea 镜像。镜像内没有 git-lfs 客户端。
- Git LFS 官方发布 API 返回 v3.8.1，macOS ARM 包预期 SHA-256 为 `0ba10e897e0496412cd86eacaed4ed554c97ddc29bc5c709d28faa5eaaa2222c`；发布包经当前代理 45 秒及直连 35 秒均超时、接收 0 字节。没有安装或运行未校验客户端。
- 新增 [一次性能力探针](../../../../../infra/platform/verify_lfs_native.py)：本地回环地址、随机容器/账号、临时 SQLite/tmpfs、资源限额、120 MiB 无害样例和自动精确清理；不调用生产站点。支持标准客户端模式与明确标记的自建 HTTP 探针模式。
- [首次运行](native-protocol-attempt1.json)在启动阶段失败，检查列表为空，容器清理 PASS。该失败不能记作上传失败或成功。

## 实际操作与验证方式

服务器命令经 `workbench exec -i i-bp1cgu6q2xx1uelxxn18` 执行，只包括 `id`、`pwd`、`df -h / /opt`、`free -m`、项目容器 `docker ps/inspect`、`gitea --version`，以及 Python ConfigParser 对已核实配置文件的白名单字段读取。没有输出凭据字段。未配置的字段记为 UNSET，不推断为无限制或关闭；环境覆盖和软件默认值尚未核实。

本地实际检查：

```bash
python3 -m py_compile infra/platform/verify_lfs_native.py
git diff --check
python3 infra/platform/verify_lfs_native.py --protocol-only --seconds 110 \
  --report docs/acceptance/evidence/lfs/2026-11-25-window-01/native-protocol-attempt1.json
python3 infra/platform/verify_lfs_native.py --protocol-only --seconds 65 \
  --report docs/acceptance/evidence/lfs/2026-11-25-window-01/native-protocol-attempt2.json
```

第二次运行补充预生成 LFS JWT 密钥，避免只读配置运行时生成该密钥的需要；该调整是排查措施，首次根因仍以诊断为准。最终结果以第二次原始报告为准。

## 未完成项与接续

LFS-01 仍为进行中：需要补查有效上传默认限额、环境覆盖、完整代理/准入接线、准确容量与备份新鲜度。

LFS-02 仍为进行中：标准 Git LFS 客户端下载、验签/摘要核对和往返兼容性尚未完成；自建 HTTP 探针不替代标准客户端验收。网页上传、HTTPS、完整准入隔离、受保护分支、并发、恢复、Office 预览均未验收。

下次先看原始实验报告，再修复具体失败；只有真实 120 MiB 上传、指针提交、下载摘要一致和私有权限反例通过，才标记相应能力完成。即便能力实验通过，也不等于生产安全验收通过。

探针自带单轮超时和容器身份核对，后续复跑使用新的报告文件名，不覆盖历史失败。本轮未开启任何线上 LFS 入口，也未重新分配团队职责。

## 2026-11-26 接续记录

负责人把上限收敛为十进制 100 MB 后，探针已同步为精确 `100000000` 字节，并修正原先固定等待约 20 秒的问题。第三次运行给足 240 秒，仍停在 Gitea 启动阶段；[原始报告](native-protocol-attempt3.json)为 `FAIL`、检查列表为空、生产未修改、容器清理 `PASS`。因此当前只能确认配置和代码检查通过，不能声称完成了 LFS 上传下载往返。
