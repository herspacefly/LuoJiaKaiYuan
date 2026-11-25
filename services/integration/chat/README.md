# 珞珈开源 AI 聊天工作台

从 Gitea 首页打开 **AI 聊天**，用现有普通账号登录。工作台顶部可以随时 **返回主页**。在 **模型设置** 选择预设或「自定义 OpenAI 兼容服务」，填写模型名和个人 API Key。自定义地址可填兼容服务的公网 HTTPS 基地址，比如 `https://api.example.com/v1`，或者完整的 `/chat/completions` 地址。模型 Key 加密保存，可替换或移除。

- 上传文件后，在发送区保留「读取附件内容并发给所选模型」即可让模型读取并总结文件。支持 UTF-8、带 BOM 的 UTF-16、GB18030 文本，以及 DOCX、XLSX、PPTX 的文字内容。单文件读取上限 2 MiB，每次读取最多 8000 字符。取消勾选仍可暂存和关联文件。PDF、图片和旧版 Office 二进制文件可暂存和下载。
- 「自动联网」让模型按任务决定是否搜索，「本轮搜索」先查再答，「关闭联网」在该轮关闭网页工具。DeepSeek 官方预设可复用模型 Key；自定义模型可在设置中单独配置个人 DeepSeek 搜索 Key。搜索查询词来自本轮输入，网页读取使用本轮输入或搜索结果中的公开链接。来源随结构化回执返回。[DeepSeek 搜索和网页读取接口](https://api-docs.deepseek.com/guides/search/)
- 发送「新建一个叫 course-notes 的私有仓库，把这些附件关联上」。工作台核实空仓库归属和可见性，并给出每个附件的下载入口。附件在聊天中暂存 24 小时，回执标明「已暂存，未提交到仓库」。
- 发送「列出我的仓库」「看看刚才那个仓库有哪些分支」「比较刚才那个仓库的 base 和 main」。比较将两端解析为提交 ID，默认显示变更文件及增删行数。原始 Diff 可以展开或下载。
- 操作卡可以复制文本和 JSON，整轮也有结构化 JSON 回执。刷新恢复当前浏览器账号最近的回执。选择 **新对话** 清空页面内续谈上下文。

每轮最多四次工具调用和四个最终平台动作，其中最多一次建库。模型可先读附件、查网页和查仓库，再发出平台动作。明确的私有建库指令可直接执行，其他建库提议需要点击带目标名称的确认卡。上一轮出现多个仓库时，请指定 `所有者/仓库`。列表分别最多展示 20 个仓库、20 个分支、10 条近期提交。单次上传最多 5 个文件、合计 10 MiB。每个账号最多保留 100 个有效附件、合计 50 MiB。全站最多暂存 5000 个文件、合计 1 GiB，已到期的文件在清理前仍计入全站额度。

选定模型会收到本轮消息、最多六条页面内近期消息、必要元数据，以及本轮实际读取的已授权附件正文和工具结果。搜索提供方只接收查询词或待取的公开 URL，且只取得用于搜索的 DeepSeek Key。回执保存处理状态和来源链接，附件正文和网页正文仅在本轮工具上下文中传递。原始 Diff 和 Gitea 授权凭据留在平台侧。

## 接口与状态

聊天 API 位于 `/platform/api/v1/chat`。使用同站会话 Cookie。修改请求需要正确的 `Origin` 和 `X-CSRF-Token`，令牌从 `GET /session` 获取。

| 接口 | 请求与响应 |
| --- | --- |
| `GET /model` | 返回提供方选项及当前模型的 `provider`、`model`、`endpoint`、`has_key`、`has_search_key` |
| `PUT /model`、`DELETE /model` | 保存 `provider`、`model`、`api_key`。自定义提供方需要 `endpoint`。可选 `search_api_key`，省略时保留旧值，空字符串清除。DELETE 移除当前模型与搜索设置 |
| `POST /attachments` | multipart 重复字段 `files`，返回暂存元数据 |
| `GET /attachments/{id}`、`DELETE /attachments/{id}` | 当前账号下载或移除暂存文件 |
| `POST /turns` | `request_id`（UUID）、`message`、`attachment_ids`，可带 `previous_turn_id`、`context`、`attachment_content`（布尔值）和 `web_search`（`auto`、`on`、`off`）。省略授权选项的旧客户端保持正文不外发、搜索关闭。重复发送同一请求返回已记录轮次，复用 ID 改请求内容返回 409 |
| `GET /turns/{id}` 或 `GET /turns?request_id={id}` | 恢复当前账号的回执，重新核对其中的仓库访问权限 |
| `POST /turns/{id}/confirm` | 用 `{"name":"目标仓库"}` 确认一次待建私有仓库，确认有效期 15 分钟 |
| `GET /turns/{id}/diff?action=0` | `action` 为从零开始的操作序号。默认返回 `{"diff":"…"}`，加 `download=1` 下载原始字节，最多 1 MiB |

回执包含 `version`、`turn_id`、`status`、`summary`、`actions` 和 `next_step`。新版回执另含 `tools`，记录工具类型、状态、简短说明及可选来源。轮次状态有 `processing`、`needs_input`、`needs_confirmation`、`succeeded`、`partial`、`failed` 和 `unknown`。动作另有 `skipped`（依赖未完成）、`unavailable`（访问权发生变化）等状态。模型的普通文本回复只随本轮请求返回。处理中的重复请求返回 HTTP 202。建库响应丢失时，交付结果为未知，后续依赖动作跳过。同名仓库的回读只能说明它存在，需用户核对后再发新指令。被中断的轮次保留已知结果，五分钟后可恢复为结果未知，服务不会自动补发建库。

## 安装和检查

[Caddy、OAuth 和 systemd 启用及回退](deploy/README.md) · [配置模板](config.env.example)

本服务复用 C03 的 OAuth/PKCE、服务器会话、CSRF 和权限请求机制。独立的 OAuth 应用、Cookie、密钥和 `chat_auth` 数据库 schema 将聊天与 C03 会话隔离。现有 integration PostgreSQL 增加 `chat_*` 表，附件字节及元数据在同一事务内暂存。迁移幂等，不触及 Gitea 数据库。Gitea 28.3.0 实测普通账号建库所需 scope 为 `write:user write:repository`，C03 保留原有只读 scope。

升级时先运行 `flask --app chat.app migrate`。现有模型记录会兼容新增的自定义地址和加密搜索 Key 字段。自定义模型出站只支持公网 HTTPS 443。服务在发送凭据前检查 DNS 结果并固定连接 IP，同时验证 URL 中的证书名称。指向内网或本站的连接和 HTTP 重定向会被拒绝。

锁定依赖使用 [C03 requirements.lock](../c03/requirements.lock)。在仓库根目录运行下列命令，统一使用 Python 3.12 虚拟环境。运行 PostgreSQL 存储测试时，由操作者通过 `CHAT_TEST_DATABASE_URL` 指向独立测试库。

```sh
export PYTHONPATH=services/integration:services/integration/c03:services/integration/chat
python3 -m unittest discover -s services/integration/chat/tests -v
python3 -m unittest discover -s services/integration/c03/tests -v
python3 services/integration/chat/deploy/verify_real.py --help
```

浏览器联调脚本只启动隔离的回环监听实例和临时数据，使用 Gitea、PostgreSQL、Caddy、Chromium 及 HTTPS 模型协议替身。真实商业模型由持有有效 Key 的项目成员在已授权测试窗口用相同流程冒烟。
