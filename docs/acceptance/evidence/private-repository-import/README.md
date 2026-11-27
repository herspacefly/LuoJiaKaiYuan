# PR #47 修复验收

范围：独立、尚未接网页和生产的私有 GitHub 核心导入模块。真实 github.com 私库授权验收尚未运行，不能将下列本地私有协议夹具冒充真实 GitHub PAT 验收。

## 发现与修复

原始版本 7b5828d 在空库检查后使用 push --mirror，能覆盖同名并发写入、删除其他并发分支/标签/notes，仍返回 OK。新增竞态测试在旧实现失败，改为逐引用 expect-empty lease、显式 refspec 和 atomic 推送后通过。禁用 clone 产生的 remote.origin.mirror 配置；仅加入 --no-mirror 不足以覆盖该配置。对真正为空的目标仍复制全部 Git 引用；不再执行危险的镜像删除语义。

本地补充探针还确认 raw --mirror 即使搭配宽泛 --force-with-lease，仍会删除未知并发分支，因此未采用该组合。此次防覆盖依赖真实 Git 服务端的引用 CAS/atomic，而不是 README 中未实现的独占锁。

原始错误分类将 URL 或提交哈希内的 401/403/404 子串当成 HTTP 状态，course401.git 的 DNS 失败会误报 AUTH_FAILED。新增反例在旧实现失败，修复为明确 HTTP 状态/原生错误匹配。实际 HTTPS 测试另暴露 Git 的 repository 'URL' not found 形式，已补齐识别与回归。

## 实际运行

- `python3 -m unittest discover -s services/repository_import/tests -v`：14 项通过，包含多种并发引用子用例。见 [unit-tests.txt](unit-tests.txt)。
- `python3 -m services.repository_import.tests.verify_https_gitea`：17 项通过。见 [https-gitea.json](https-gitea.json)。源是本地自建 HTTPS 私有 Git 协议夹具，目标为锁定摘要的真实 Gitea 容器；随机凭据独立、不写报告。验证原生 Git ASKPASS 认证、读写凭据不串用、私有非空目标、分支/标签、401/403/404、不可信 CA 拒绝、真实 Gitea 并发写入保护及平台特殊引用原子拒绝。
- `python3 -m compileall -q services/repository_import`、`git diff --check` 通过。
- 此次 Gitea 实际拒绝 refs/pull，确认所有分支/标签也未部分写入；模块明确返回 PUSH_REJECTED。没有通过过滤引用或忽略失败冒充“完整镜像成功”。
- 所有测试容器按随机名称和 label 核对后删除；临时目录/随机凭据随测试销毁，无生产变更。

HTTPS 测试首次对 Gitea 刚完成 push 的 empty 字段立即断言失败，改为等待原生异步 post-receive 更新；平台特殊引用拒绝后的 API 空列表假设也不可靠，改为直接读取临时 Gitea 仓库的实际 Git 引用，确认没有部分写入。没有削弱成功判据。

[source-hashes.json](source-hashes.json) 绑定被测文件。CI 工作流在全新 hosted VM 运行相同测试，无外部私库或平台管理凭据。CI 远端实际状态以精确 PR head 的检查记录为准，不因存在 workflow 文件就声称通过；未修改分支保护或批准评审。

## 尚未完成的外部验收

没有专用真实 GitHub 私库和限定读取 PAT，未运行 github.com 的真实私源授权、SSO 或实际出口链路验收；已向用户询问是否补充凭据，或明确按未接线核心模块范围合并。默认不转交现有 GitHub CLI OAuth Token、不修改用户源仓库可见性、不操作生产仓库。不能把这份报告作为现役网页迁移功能已经交付的证明。
