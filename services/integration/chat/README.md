# 珞珈开源 AI 聊天工作台

从 Gitea 首页打开 **AI 聊天**，用现有普通账号登录。工作台顶部可以随时 **返回主页**。在 **模型设置** 中选择供应商并填写个人 API Key。工作台会尝试读取该 Key 可见的模型目录，也可点击 **获取模型列表**。供应商没有开放目录时，仍可手填模型 ID。自定义服务可填写基地址和协议，支持 OpenAI Chat Completions、OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent。对带有固定请求路径的协议，也可以粘贴相匹配的完整接口地址。

设置页的 **JSON** 可导入、编辑及复制连接配置。可用 `"request_options": {"temperature": 0.3}` 等配置调整生成参数，具体字段取决于协议和模型。复制的配置不会包含密钥。保存时，只有供应商、地址、协议和认证都一致才可继续使用原模型 Key。搜索服务更换时需重新填写其 Key。**用量** 显示最近 30 天工作台接受的模型响应次数及上游报告的 token，保留 90 天。独立搜索用量未计入。使用 DeepSeek 或 OpenRouter 官方接口时，可另查 DeepSeek 账户余额或 OpenRouter 当前 Key 的用量和额度。

- 上传文件后，在发送区保留「读取附件内容并发给所选模型」即可让模型读取并总结文件。支持 UTF-8、带 BOM 的 UTF-16、GB18030 文本，以及 DOCX、XLSX、PPTX 的文字内容。单文件读取上限 2 MiB，每次读取最多 8000 字符。取消勾选仍可暂存和关联文件。PDF、图片和旧版 Office 二进制文件可暂存和下载。
- 「自动联网」让模型按任务决定是否搜索，「本轮搜索」先查再答，「关闭联网」在该轮关闭网页工具。OpenAI、Anthropic、DeepSeek 官方连接可用同一个模型 Key 搜索。自定义网关可选 OpenAI、Anthropic、DeepSeek、Brave、Tavily、Exa、Firecrawl、Parallel 或 Perplexity，填写对应搜索服务的 Key。搜索词须来自本轮输入。支持网页读取的后端可读取本轮输入或搜索结果中的公开链接。来源随结构化回执返回。[OpenAI Web Search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Anthropic Web Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) · [DeepSeek 搜索和网页读取](https://api-docs.deepseek.com/guides/search/)
- 发送「新建一个叫 course-notes 的私有仓库，把这些附件关联上」。工作台核实空仓库归属和可见性，并给出每个附件的下载入口。附件在聊天中暂存 24 小时，回执标明「已暂存，未提交到仓库」。
- 发送「列出我的仓库」「看看刚才那个仓库有哪些分支」「比较刚才那个仓库的 base 和 main」。比较将两端解析为提交 ID，默认显示变更文件及增删行数。原始 Diff 可以展开或下载。
- 勾选仓库内容授权并在消息里写明 `所有者/仓库`，助手可读取该仓库的目录和文本文件。读取固定到具体提交，账户权限由 Gitea 检查。可让助手生成报告或补丁草稿，点击回执里的文件下载。草稿暂存 24 小时。
- 对话侧栏可以回看本轮执行过的工具。操作卡可以复制文本和 JSON，整轮也有结构化 JSON 回执。刷新恢复当前浏览器账号最近的回执。选择 **新对话** 清空页面内续谈上下文。

每轮最多四次工具调用和四个最终平台动作，其中最多一次建库。模型可先读附件、查网页和查仓库，再发出平台动作。明确的私有建库指令可直接执行，其他建库提议需要点击带目标名称的确认卡。上一轮出现多个仓库时，请指定 `所有者/仓库`。列表分别最多展示 20 个仓库、20 个分支、10 条近期提交。单次上传最多 5 个文件、合计 10 MiB。每个账号最多保留 100 个有效附件、合计 50 MiB。全站最多暂存 5000 个文件、合计 1 GiB，已到期的文件在清理前仍计入全站额度。

选定模型会收到本轮消息、最多六条页面内近期消息、必要元数据，以及本轮实际读取的已授权附件、仓库正文和工具结果。搜索服务只接收本轮查询词或待取的公开 URL，并使用自身的凭据。回执保存处理状态和来源链接，工具读取的附件、仓库和网页正文仅在本轮工具上下文中传递。原始 Diff 和 Gitea 授权凭据留在平台侧。

## 与参考项目的功能差距

| 参考功能 | 当前工作台覆盖范围 |
| --- | --- |
| CC Switch 供应商切换、模型发现和原始配置 | 供应商目录、模型发现、可编辑的工作台 JSON，以及每个账号一个正在使用的连接。桌面客户端的多配置同步、订阅 OAuth 和本机配置文件管理仍有差距。 [CC Switch 供应商配置](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/2-providers/2.1-add.md) |
| CC Switch 用量、额度和订阅查询 | 30 天工作台调用汇总。可查 DeepSeek 账户余额及 OpenRouter Key 用量。其他供应商的组织账单、账户额度和订阅状态未接入。 [DeepSeek 余额接口](https://api-docs.deepseek.com/api/get-user-balance/) · [OpenRouter Key 用量](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key) |
| DeepSeek Harness 的任务与工具执行 | 工作台采用对话、工具状态、动作和文件回执布局。支持搜索、仓库文件读取、附件分析、建库、比对版本和生成文件。Harness 的终端、分支工作副本、插件和持续任务依赖独立运行环境。 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) |
| Hermes 的工具和提供方设置 | 工作台配置模型及搜索各自的凭据，提供网页搜索与部分后端的网页读取。浏览器控制、消息渠道、计划任务与其他外部工具未集成。 [Hermes 网页工具](https://hermes-agent.nousresearch.com/docs/user-guide/features/web-search) |

## 接口与状态

聊天 API 位于 `/platform/api/v1/chat`。使用同站会话 Cookie。修改请求需要正确的 `Origin` 和 `X-CSRF-Token`，令牌从 `GET /session` 获取。

| 接口 | 请求与响应 |
| --- | --- |
| `GET /model` | 返回 `providers`、`search_providers` 和当前模型。密钥仅返回是否已配置，`provider_balance` 表示可直接查询余额的供应商 |
| `PUT /model`、`DELETE /model` | 保存 `provider`、`model`，可附 `endpoint`、`protocol`、`auth`、`api_key`、`search_provider`、`search_model`、`search_api_key`、`reasoning_effort`、`max_output_tokens`、`request_options`。DELETE 移除当前模型与搜索设置 |
| `POST /models/discover` | 提交 `provider` 及可选 `endpoint`、`protocol`、`auth`、`api_key`，返回 `models` 数组，其中每项有 `id`、`label`。最多返回首批 200 项。相同连接可使用保存的 Key。拉取目录不会保存配置 |
| `GET /usage`、`GET /usage/provider` | `usage` 返回最近 `days` 天的 `rows`，包含供应商、模型、响应次数、报告 token 次数及总量。`usage/provider` 查询当前已保存的 DeepSeek 或 OpenRouter 官方连接并返回计价单位 |
| `POST /attachments` | multipart 重复字段 `files`，返回暂存元数据 |
| `GET /attachments/{id}`、`DELETE /attachments/{id}` | 当前账号下载或移除暂存文件 |
| `POST /turns` | `request_id`（UUID）、`message`、`attachment_ids`，可带 `previous_turn_id`、`context`、`attachment_content`、`repository_content`（两者为布尔值）和 `web_search`（`auto`、`on`、`off`）。省略授权选项的旧客户端保持正文不外发、搜索关闭。重复发送同一请求返回已记录轮次，复用 ID 改请求内容返回 409 |
| `GET /turns/{id}` 或 `GET /turns?request_id={id}` | 恢复当前账号的回执，重新核对其中的仓库访问权限 |
| `POST /turns/{id}/confirm` | 用 `{"name":"目标仓库"}` 确认一次待建私有仓库，确认有效期 15 分钟 |
| `GET /turns/{id}/diff?action=0` | `action` 为从零开始的操作序号。默认返回 `{"diff":"…"}`，加 `download=1` 下载原始字节，最多 1 MiB |

回执包含 `version`、`turn_id`、`status`、`summary`、`actions` 和 `next_step`。新版回执另含 `tools`，记录工具类型、状态、简短说明及可选来源。轮次状态有 `processing`、`needs_input`、`needs_confirmation`、`succeeded`、`partial`、`failed` 和 `unknown`。动作另有 `skipped`（依赖未完成）、`unavailable`（访问权发生变化）等状态。模型的普通文本回复只随本轮请求返回。处理中的重复请求返回 HTTP 202。建库响应丢失时，交付结果为未知，后续依赖动作跳过。同名仓库的回读只能说明它存在，需用户核对后再发新指令。被中断的轮次保留已知结果，五分钟后可恢复为结果未知，服务不会自动补发建库。

## 安装和检查

[Caddy、OAuth 和 systemd 启用及回退](deploy/README.md) · [配置模板](config.env.example)

本服务复用 C03 的 OAuth/PKCE、服务器会话、CSRF 和权限请求机制。独立的 OAuth 应用、Cookie、密钥和 `chat_auth` 数据库 schema 将聊天与 C03 会话隔离。现有 integration PostgreSQL 增加 `chat_*` 表，附件字节及元数据在同一事务内暂存。迁移幂等，不触及 Gitea 数据库。Gitea 28.3.0 实测普通账号建库所需 scope 为 `write:user write:repository`，C03 保留原有只读 scope。

升级时先运行 `flask --app chat.app migrate`。迁移添加配置和用量表字段，保留原加密模型及搜索 Key。原单独保存的 DeepSeek 搜索 Key 对应显式 DeepSeek 搜索设置。内置预设和自定义模型出站使用公网 HTTPS 443。发送凭据前检查 DNS 并固定连接 IP，同时验证 URL 中的证书名称。指向内网或本站的连接和 HTTP 重定向会被拒绝。

锁定依赖使用 [C03 requirements.lock](../c03/requirements.lock)。在仓库根目录运行下列命令，统一使用 Python 3.12 虚拟环境。运行 PostgreSQL 存储测试时，由操作者通过 `CHAT_TEST_DATABASE_URL` 指向独立测试库。

```sh
export PYTHONPATH=services/integration:services/integration/c03:services/integration/chat
python3 -m unittest discover -s services/integration/chat/tests -v
python3 -m unittest discover -s services/integration/c03/tests -v
python3 services/integration/chat/deploy/verify_real.py --help
```

浏览器联调脚本只启动隔离的回环监听实例和临时数据，使用 Gitea、PostgreSQL、Caddy、Chromium 及 HTTPS 模型协议替身。真实商业模型由持有有效 Key 的项目成员在已授权测试窗口用相同流程冒烟。
