# Office 文件薄集成层

该目录实现 DOCX、XLSX、PPTX 与 ONLYOFFICE Document Server 之间的最小安全边界。文件内容和版本仍属于 Gitea/Git/LFS；此处不解析 Office 二进制，也不创建第二套文档版本系统。

当前 `office/core.py` 已实现并可独立执行检查的规则包括：

- 只接受 DOCX、XLSX、PPTX，单文件最大为十进制 100,000,000 字节；
- 校验仓库 ID、分支、仓库内相对路径和 Git blob SHA；
- 使用仓库、分支、路径和 blob SHA 生成版本固定的 ONLYOFFICE document key；
- 生成中文、关闭聊天/评论/审阅的轻量编辑配置和 HS256 JWT；
- 区分无修改、最终保存和强制保存回调；
- 校验回调签名、文档 key 和编辑后文件下载地址，下载地址必须与配置的 Document Server 精确同源。

`office/workflow.py` 已实现与 Web 框架无关的打开/保存流程：只读用户得到预览配置；可写用户保存前重新检查 push 权限和当前 blob SHA；最终写入仍把打开时/上次保存后的 blob SHA 作为 Gitea 更新前置条件，版本变化时拒绝覆盖。对 LFS 文件使用接口的 `lfs_size` 而不是约百字节的指针大小判断 100 MB 上限。

`office/adapters.py` 已实现固定 HTTPS origin、禁止自动重定向、响应大小受限的 Gitea/Document Server 适配器。Gitea 读取使用 `/media` 取得真实 LFS 内容，保存使用 Contents API 的 `branch + sha + content`，并从响应的 `content.sha` 取得下一版本；API 错误正文不会返回给用户。

HTTP 和持久化适配层必须完成以下步骤后才能上线：

1. 通过 Gitea OAuth 取得当前用户的 `read:user write:repository`，访问令牌只以服务端加密形式短时保存。
2. 每次打开、原件下载和保存前重新读取仓库权限；没有 `pull` 时返回 404，没有 `push` 时只能预览。
3. 编辑会话保存在现有 integration PostgreSQL，最长一小时；只存仓库 ID、分支、路径、打开时 blob SHA、加密授权引用和随机 capability 摘要。
4. Document Server 通过一次性短期地址读取 `/media` 返回的真实 LFS 内容；地址中不放 OAuth Token。
5. 回调下载时禁止重定向，限制为已配置 Document Server 的 HTTPS origin，并流式限制到 100,000,000 字节。
6. 写回前重新取得当前 blob SHA；与打开时不同就返回冲突，绝不覆盖别人已保存的版本。
7. 使用 Gitea Contents API 写回同一分支并带原 blob SHA，提交信息为用户可见的文档保存说明；`.gitattributes` 让 Gitea 继续把 Office 文件存入 LFS。
8. 回调成功按 ONLYOFFICE 协议返回 `{"error": 0}`；任何权限、版本、大小或来源错误均不伪装成功。

Document Server 必须部署在独立资源足够的节点或扩容后的平台节点。当前已盘点服务器约 3.5 GiB 内存，不应在尚未测量余量时把 Document Server 直接塞进现役 Gitea 主机。

运行纯规则测试：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/office \
  python3 -m unittest discover -s services/integration/office/tests -v
```

依据为 ONLYOFFICE 官方的 [Callback handler](https://api.onlyoffice.com/docs/docs-api/usage-api/callback-handler)、[JWT security](https://api.onlyoffice.com/docs/docs-api/get-started/how-it-works/security/) 和 [document permissions](https://api.onlyoffice.com/docs/docs-api/usage-api/config/document/permissions)。
