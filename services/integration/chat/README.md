# 珞珈开源 AI 聊天工作台

点击页面右下角的 **AI 助手** 即可用当前珞珈开源账号在站内打开对话。需要更大的空间时，可以从侧栏打开同一会话所在的完整工作台。仓库页面可在输入区选择 **使用当前仓库**，由服务端核对账号是否仍有访问权限。

首次使用时，点击输入框下方的 **配置模型**，选择供应商并填写个人 API Key。工作台会尝试读取该 Key 可见的模型目录，也可点击 **获取模型列表**。供应商没有开放目录时，仍可手填模型 ID。自定义服务可填写基地址和协议，支持 OpenAI Chat Completions、OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent。对带有固定请求路径的协议，也可以粘贴相匹配的完整接口地址。

工作台顶部可切换到 **图形界面**。会话导航可以新建、搜索和归档对话，底部账号入口打开模型设置。窄屏时从标题旁按钮打开会话导航。会话标题下方可切换 **对话**、**执行记录**、**上下文** 和 **附件**。输入区可选择仓库、设置权限和推理强度、上传附件并查看上下文圆环。已有对话切换仓库时会打开新对话，保留历史。

侧栏和完整工作台共享账号、模型、对话和回执。新对话在第一条消息发出时保存，之后可以打开、重命名、标记未读或归档。归档区可以恢复对话。每个账号可同时保留 100 个未归档对话，每个对话最多 100 轮。已保存的消息支持 **编辑** 和 **撤回到这里**，两者都会新建分支并把该条消息放回输入框。

模型回复通过 SSE 逐段显示，工具开始、完成及最终回执也在同一个连接中送达。点 **停止** 后，工作台会在下一次收到模型数据或开始后续步骤前检查停止状态，正在执行的操作会核实并保留结果。刷新或断网后可以取回已保存的回执。回复正文、澄清问题和行动计划由同一个模型生成，浏览器收到答复正文和工具状态，回执在完整计划校验完成后生成。

左栏提供任务示例、记忆和用量与费用，会话标签提供执行记录、上下文和附件。

- **记忆系统**：手动维护的事实、偏好和背景（最多 100 条、单条 500 字符）。每轮按「置顶优先、最近优先」最多发送 20 条 / 2000 字符，界面会显示实际注入量；平台不会从对话里自动抽取记忆。
- **Agent 的免费搜索**：DuckDuckGo 即时回答与维基百科，无需配置 Key，每个账号每天 60 次，只覆盖摘要与百科条目；需要全网结果时仍要配置搜索服务。
- **费用明细**：按供应商回传的 token 与维护的单价表估算，单轮回执下方显示「本轮费用 ≈ ¥…」，面板给出按模型的调用次数与估算合计。单价默认沿用 DeepSeek 官方定价页与 dsh-cost-meter 价目快照（MIT，2026-11-05），按 `CHAT_USD_CNY`（默认 7.2）折算人民币；可用 `CHAT_PRICE_TABLE` 指向 `[["模型前缀", "输入单价 USD", "输出单价 USD"], …]` 覆盖。估算不含峰谷价、缓存折扣与长上下文加价，**不是账单**。
- **上下文洞察 / 轨迹 / 画廊**：分别展示本轮请求的上下文构成、每轮的工具与动作时间线、对话里的附件；都是既有数据的不同视图，不额外存储。

设置页的 **JSON** 可导入、编辑及复制连接配置。可用 `"request_options": {"temperature": 0.3}` 等配置调整生成参数，具体字段取决于协议和模型。复制的配置不会包含密钥。保存时，只有供应商、地址、协议和认证都一致才可继续使用原模型 Key。搜索服务更换时需重新填写其 Key。在 **工具与用量** 查看调用、模型回传的 Token 及费用估算。Token 数据保留 90 天。独立搜索用量未计入。使用 DeepSeek 或 OpenRouter 官方接口时，可另查 DeepSeek 账户余额或 OpenRouter 当前 Key 的用量和额度。

- 上传文件后，在发送区保留「读取附件内容并发给所选模型」即可让模型读取并总结文件。支持 UTF-8、带 BOM 的 UTF-16、GB18030 文本，以及 DOCX、XLSX、PPTX 的文字内容。单文件读取上限 2 MiB，每次读取最多 8000 字符。取消勾选仍可暂存和关联文件。PDF、图片和旧版 Office 二进制文件可暂存和下载。
- 「自动联网」让模型按任务决定是否搜索，「本轮搜索」先查再答，「关闭联网」在该轮关闭网页工具。OpenAI、Anthropic、DeepSeek 官方连接可用同一个模型 Key 搜索。自定义网关可选 OpenAI、Anthropic、DeepSeek、Brave、Tavily、Exa、Firecrawl、Parallel 或 Perplexity，填写对应搜索服务的 Key。搜索词须来自本轮输入。支持网页读取的后端可读取本轮输入或搜索结果中的公开链接。来源随结构化回执返回。[OpenAI Web Search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Anthropic Web Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) · [DeepSeek 搜索和网页读取](https://api-docs.deepseek.com/guides/search/)
- 发送「找 GitHub 上 README 提到 vector database、Star 较多的公开仓库」或「列一下 GitHub Star 最高的公开仓库」。结果卡包含仓库链接、Star 数、分支和简介，并标出 GitHub 返回的部分结果。关键词来自当前消息。此工具在允许联网时可用，使用 GitHub 的公开索引，无需另配 GitHub Key。[GitHub 仓库搜索 API](https://docs.github.com/en/rest/search/search) · [README 搜索](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories#search-based-on-the-contents-of-a-repository)
- 发送「列出我的仓库」「看看刚才那个仓库有哪些分支」「比较刚才那个仓库的 base 和 main」。比较将两端解析为提交 ID，默认显示变更文件及增删行数。原始 Diff 可以展开或下载。
- 发送「读取这个项目的 README 并总结」或指定 `所有者/仓库`。助手可按任务读取当前账号有权访问的公开和私有仓库目录、普通文本文件，并生成可下载的报告或补丁草稿。读取得到具体提交和文件版本。单文件上限 128 KiB，分段读取。疑似密钥、二进制、符号链接、子模块和 LFS 指针会被过滤。草稿暂存 24 小时。
- 对话侧栏可以定位消息和执行过的步骤。操作卡可以复制文本和 JSON，整轮也有结构化 JSON 回执。选择 **新对话** 清空输入区和续谈上下文，已有对话留在历史侧栏。

每轮最多四次工具调用和四个最终平台动作，其中最多一次建库。模型可先读附件、查网页和查仓库，再发出平台动作。上一轮出现多个仓库时，请指定 `所有者/仓库`。每页最多展示 20 个仓库，单次最多展示 20 个分支或 10 条近期提交。单次上传最多 5 个文件、合计 10 MiB。每个账号最多保留 100 个有效附件、合计 50 MiB。全站最多暂存 5000 个文件、合计 1 GiB，已到期的文件在清理前仍计入全站额度。

选定模型会收到本轮消息、最多六条对话中的近期消息、必要元数据、账号在记忆系统里维护的条目（最多 20 条 / 2000 字符），以及本轮实际读取的已授权附件、仓库正文和工具结果。搜索服务只接收本轮查询词或待取的公开 URL，并使用自身的凭据。已登录账号的对话历史保存在平台，包括用户消息、模型答复、处理状态和来源链接。工具读取的附件、仓库和网页正文只直接进入本轮工具上下文。搜索或查看由仓库工具生成的历史答复时，会重新核对仓库访问权。原始 Diff 和 Gitea 授权凭据留在平台侧。

## Agent 权限与仓库操作

默认权限 **随工作区切换**。未选择工作区时可在当前账号有写权限的仓库中申请操作。选中工作区后，默认仅可在该仓库申请修改。用户可以明确选择 **只读**、**所选仓库可写** 或 **账号授权范围内可写**，此前手动选择的偏好仍保留。所有模式都可以按需读取账号可访问的仓库，写入继续逐项确认。需要临时按账号范围准备操作时，可发送「执行：在 `所有者/仓库` 中创建问题，标题为课程反馈」。此命令仅适用于该轮。开启 **计划模式** 后，本轮始终以只读权限运行。

- 可以创建私有仓库、从已核实的提交创建分支、添加或修改或删除文本文件，并一次性提交并推送到分支。单次提交最多 6 个文件、合计 24 KiB。已有仓库的默认分支和受保护分支通过合并请求处理。空仓库支持首次提交。Gitea 写入后回读提交和分支。如果并发改变了分支父节点，回执保留可观察的提交并显示待核实。
- 选择仓库并使用 **所选仓库可写**，或在 **账号授权范围内可写** 下直接说「请在 `所有者/仓库` 中把 `config.yaml` 改为 `enabled: true`」。工作台可以创建和改写普通文本文件，文件名可以没有扩展名。简单的明确指令可直接出审批卡。空仓库直接提交，已有仓库默认创建功能分支、提交并开合并请求。创建遇到同名文件时，可以明确要求修改原文件。
- 图片、PDF、Office 文档、音视频或压缩包等可以按原始字节新增和替换。上传一份文件后，可说「请在 `所有者/仓库` 中用附件替换 `assets/logo.png`」。单次附件提交最多 10 MiB。高级操作支持最多 16 KiB 的 Base64 内容，也可按明确的偏移量替换字节区间。确认卡会列出路径、原 blob ID、字节数及 SHA-256。格式专用的语义编辑使用对应的编辑器。
- 对 DOCX、XLSX 和 PPTX，可说「执行：把所选附件用 LFS 上传到当前仓库的 `课件/答辩.pptx`」。确认后提交附件和必要的 LFS 规则，已有默认分支走功能分支和合并请求。聊天附件沿用 10 MiB 限额，更大的 Office 文档可说「打开当前仓库的 LFS 上传页」。也可说「打开当前仓库的 `课件/答辩.pptx`」进入原生 Office 编辑器。
- 仓库管理员可修改简介和网站地址、重命名、归档和解除归档、切换默认分支，以及授予或撤销直接协作者的读写权限。切换默认分支前核对目标提交和分支保护。发布公开仓库走发布审核流程。 [Gitea 仓库设置接口](https://docs.gitea.com/api/operations/repo-edit/)
- 在工作台说「在当前仓库运行 `test.yml`」或「运行 `deploy.yml` 并给我运行链接」，可触发该仓库自己的 Gitea Actions 工作流。工作流需要声明 `workflow_dispatch`。省略分支时可用默认分支，必要时先列出仓库工作流。工作台按当前账号的仓库权限提交任务，沿用一次确认，回执提供运行编号和记录链接。也可以用「列出当前仓库最近的工作流运行」查看状态，再按运行 ID 查询详情。 [Gitea 工作流运行接口](https://docs.gitea.com/api/operations/get-workflow-runs/)
- 问题与合并请求都能在对话里完成：列出、读取（含最近评论和评审）、创建、评论、关闭或重开；合并请求还能提交「批准」「请求修改」或普通评审评论。设置标签前会先查询仓库标签，不存在的标签不会发送写入请求。
- 工作台可查询合并请求状态并在确认后压缩合并到未受保护的目标分支。执行会核对目标与来源提交并使用当前账号。受保护分支的最终合并依赖 C08 可信门禁。见 [C08 当前可运行边界](../c08/README.md#当前可运行边界)。
- 账号级动作不需要工作区。可以读取和更新资料、管理 SSH 公钥、查看和删除访问令牌、管理通知和星标。可以查看和创建组织，查询组织团队与成员，并按团队 ID 添加或移除成员。变更团队成员前，可核对具体团队权限和目标用户。访问令牌只显示名称、范围和签发时间。 [Gitea 组织团队接口](https://docs.gitea.com/api/operations/tags/organization/)
- 站内搜索 `search_platform` 覆盖仓库、账号、问题与合并请求三类，结果来自平台自身索引；仓库与账号搜索受当前账号可见范围限制。
- 可以列出和创建发布，标签必须已在仓库中存在。完整权限下还能派生仓库或删除整个仓库；删除会先核对管理员权限，执行后回读确认仓库已无法访问。
- 仓库内的长尾接口用 **读取仓库接口** 与 **调用仓库接口** 覆盖：前者只读，例如 `milestones`；后者可发 POST、PATCH、PUT、DELETE。两者都限定在仓库内路径，不能读写 `contents` 与 `git` 路径（文件内容仍走仓库文件工具，避免绕过密钥路径过滤），写操作同样需要一次确认。
- Gitea 接收任务后由仓库关联的 Runner 领取。仓库维护者可在 **仓库设置 → Actions → Runners** 获取仓库级注册令牌，在独立执行机器上注册容器 Runner。CI、测试和发布步骤由仓库工作流定义。部署工作流使用仓库所有者配置的目标及 secrets。[Gitea 工作流派发](https://docs.gitea.com/api/operations/actions-dispatch-workflow/) · [Gitea Runner 注册](https://docs.gitea.com/runner/registration/)

待批准操作有独立确认号和 15 分钟有效期。当前对话只有最新一步待确认时，可以直接发送「确认」或「取消」。存在多条待确认操作时，可逐项操作卡确认。服务端在确认后重新读取当前权限和关键目标状态，确认号只能使用一次。拒绝操作会取消它及后续步骤，之前已确认且成功的操作仍留在回执中。

## 工作台操作

打开 AI 工作台或侧栏时会接续主站登录。站点启用[站内登录接续](../../../infra/platform/gitea-first-party-oauth/README.md)后，已登录的普通账号首次使用即可进入。管理员入口及授权范围变更沿用 Gitea 的确认流程。拖动 **AI 助手** 可以调整位置，浏览器会记住。点击打开侧栏，右键、按 Shift+F10 或点击旁边的「···」可以打招呼、让她休息、调整大小、还原位置，也可以打开分配给自己的问题和合并请求。休息时轻点她即可唤醒。工作台已经打开时，点击她会聚焦输入框。助手会随鼠标靠近、拖动和对话进度切换表情。

1. 从首页选择任务示例，或直接描述要完成的事情。示例会填入输入框，发送前仍可编辑。查询仓库内容可以先选仓库；如果还不确定仓库名，先发「请列出我能访问的仓库」。
2. 在输入框下方直接切换 **计划模式**，或点左下角的 **+** 菜单添加文件、切换计划模式、压缩上下文。可通过权限菜单调整本次使用的仓库范围，选 **随工作区切换** 可恢复自动设置。
3. 在对话中阅读结果及审批预览。待确认提示可以定位到具体操作；同一任务有多个写入步骤时逐项确认。**执行记录** 可按轮次定位消息和回执，**附件** 汇总发送或生成的文件。
4. 在侧栏搜索标题及消息正文。搜索结果会定位到匹配的轮次。归档可直接打开阅读，点击 **恢复对话** 后可继续发送。切换对话后可返回本次页面里未发送的草稿和附件。
5. 从左栏直接打开 **任务示例**、**记忆** 或 **用量与费用**。标题旁的 **宠物设置** 可预览并选择像素螃蟹、Deepy 或鲸鱼娘，也可以关闭显示。内置选择按账号保存，自定义图片留在当前浏览器。宠物显示在桌面工作台输入框的右上方，鲸鱼娘在桌面完整工作台中使用更大的舞台。模型和仓库选择可输入名称筛选，权限与联网搜索可直接选中，也支持方向键切换。输入框的圆环可查看上下文估算，推理滑杆提供五档，并在支持的连接上应用相应推理强度。颜色跟随系统明暗偏好，减少动态效果时关闭装饰性动画。

**上下文** 显示草稿和续谈的 Token 估算、待发送附件、模型容量及记忆数量。至少 5 轮后可从 **+** 菜单压缩上下文，或在 **上下文** 页签压缩或取消压缩。服务端保存覆盖轮数，发送时重新核对历史回执权限后生成摘要。压缩本身无需模型调用。输入区的附件复选框控制是否允许模型读取本次附件内容。

输入框相关接口保留在 `/platform/api/v1/chat` 下。

| 接口 | 请求与响应 |
| --- | --- |
| `GET /composer`、`PUT /composer` | 按账号读取和更新偏好。PUT 接受 `plan`、`permission`、`pet`，同时兼容旧客户端的 `effort`、`target`。权限偏好可设为 `auto`，工作台会根据是否选中仓库向 `/turns` 提交具体权限 |
| `GET /attachments/{id}/preview` | 按文件头返回受支持的图片格式。非图片返回 415 `NOT_AN_IMAGE` |
| `GET /conversations/{id}/stats` | 返回会话用量与压缩覆盖范围 `turn_count`、`kept` |
| `POST /conversations/{id}/compaction`、`DELETE /conversations/{id}/compaction` | 开启或取消压缩。少于 5 轮返回 409 `NOTHING_TO_COMPACT`，归档对话返回 409 `CONVERSATION_ARCHIVED` |

## 与 GitHub CLI 的能力对照

日常协作可在对话中发起及确认。下表按 `gh` 的命令组列出覆盖范围与仍需原管理入口完成的操作。

| gh 命令组 | 工作台 | 覆盖与缺口 |
| --- | --- | --- |
| `gh auth` | 部分 | 用现有平台账号 OAuth 登录；可查看和删除访问令牌、增删 SSH 公钥；签发新令牌需要密码再验证，仍在账号设置页完成 |
| `gh repo` | 部分 | 创建（私有）、列出、查看分支与提交、改简介与网站、重命名、归档、切换默认分支、派生、删除。仓库转移仍走原生入口 |
| `gh issue` | 是 | 列表、查看、创建、评论、关闭或重开、设置标签 |
| `gh pr` | 部分 | 列表、查看、创建、评论、评审、关闭或重开。可直接合并到未受保护的分支，受保护分支由可信门禁处理 |
| `gh release` | 部分 | 列表、创建；不能上传附件、编辑或删除 |
| `gh workflow` / `gh run` | 支持常用操作 | 列出和触发工作流、列出和查询运行、确认后取消或重跑。回执记录实际运行状态与尝试次数 |
| `gh label` / `gh milestone` | 部分 | 标签可列出并在问题上使用；创建与修改走通用接口 |
| `gh search` | 部分 | 站内搜索仓库、账号、问题与合并请求；GitHub 公开仓库搜索另有一个工具 |
| `gh api` | 是 | `read_api` / `call_api` 覆盖仓库内其余接口；`read_account_api` / `call_account_api` 覆盖账号级接口，写操作需要一次确认 |
| `gh gist`、Pages、Codespaces、Discussions、Sponsors | 无 | 平台没有等价产品能力，不设空壳入口 |

每轮最多四个平台动作；评论、评审、合并、发布、派生、删除、账号写入和通用写接口都会先给出确认卡，确认时显示方法、路径和请求体。问题关闭与重开、合并请求关闭、标签变更、密钥与令牌删除、资料更新都会和确认时的状态比对，目标在这期间发生变化时返回「需要重新读取」，不会盲写。

已部署业务模块的工作台入口按当前账号能力提供。

| 模块 | 对话中可发起的操作 |
| --- | --- |
| 发布审核 | 列出我的申请或待审申请、查看申请、提交公开申请及审查授权。审核员可查看和重试审查、通过或驳回。部署需启用审核服务的本机接线 |
| 获奖 | 查询可申报奖项、仓库申报和个人审核待办。仓库管理者可申报，指定审核员可领取或处理待办。证明文件上传和赛事设置使用原入口 |
| 组织与团队 | 查询组织和团队，按成员权限执行建组织和增删团队成员 |
| 站点账号管理 | 管理员额外连接独立 OAuth 后可查询站点账号，确认禁用或恢复登录、授予或撤销其他账号的管理员角色 |
| Office 与 Git LFS | 定位 Office 文档并打开原生编辑器。可用附件提交新的受支持 Office 文件并走 LFS 与 PR。原生编辑器提供文档内容编辑 |
| 上游同步 | 预览公开上游与目标分支、确认排队、查询任务阶段和结果。私有上游的凭据从专用表单提供 |

## 与参考项目的功能差距

| 参考功能 | 当前工作台覆盖范围 |
| --- | --- |
| CC Switch 供应商切换、模型发现和原始配置 | 供应商目录、模型发现、可编辑的工作台 JSON，以及每个账号一个正在使用的连接。桌面客户端的多配置同步、订阅 OAuth 和本机配置文件管理仍有差距。 [CC Switch 供应商配置](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/2-providers/2.1-add.md) |
| CC Switch 用量、额度和订阅查询 | 30 天工作台调用汇总。可查 DeepSeek 账户余额及 OpenRouter Key 用量。其他供应商的组织账单、账户额度和订阅状态未接入。 [DeepSeek 余额接口](https://api-docs.deepseek.com/api/get-user-balance/) · [OpenRouter Key 用量](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key) |
| DeepSeek Harness 的任务与工具执行 | 工作台采用对话、工具状态、动作和文件回执布局。支持搜索、仓库文件读取、附件分析、建库、比对版本和生成文件。Harness 的终端、分支工作副本、插件和持续任务依赖独立运行环境。 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) |
| Hermes 的工具和提供方设置 | 工作台配置模型及搜索各自的凭据，提供网页搜索与部分后端的网页读取。浏览器控制、消息渠道、计划任务与其他外部工具未集成。 [Hermes 网页工具](https://hermes-agent.nousresearch.com/docs/user-guide/features/web-search) |

## 接口与状态

聊天 API 位于 `/platform/api/v1/chat`，使用同站会话 Cookie。修改请求需要正确的 `Origin` 和 `X-CSRF-Token`，令牌从 `GET /session` 获取。工作台从会话响应取得当前账号 ID，后续通过 `X-Chat-Account-ID` 提交预期账号。账号不一致时返回 409 `CHAT_ACCOUNT_CHANGED`，并要求重新核对登录状态。

| 接口 | 请求与响应 |
| --- | --- |
| `GET /model` | 返回 `providers`、`search_providers` 和当前模型。密钥仅返回是否已配置，`provider_balance` 表示可直接查询余额的供应商 |
| `PUT /model`、`DELETE /model` | 保存 `provider`、`model`，可附 `endpoint`、`protocol`、`auth`、`api_key`、`search_provider`、`search_model`、`search_api_key`、`reasoning_effort`、`max_output_tokens`、`context_window_tokens`、`request_options`。DELETE 移除当前模型与搜索设置 |
| `POST /models/discover` | 提交 `provider` 及可选 `endpoint`、`protocol`、`auth`、`api_key`，返回 `models` 数组，其中每项有 `id`、`label` 和可选 `context_window_tokens`。最多返回首批 200 项。相同连接可使用保存的 Key。拉取目录不会保存配置 |
| `GET /usage`、`GET /usage/provider` | `usage` 返回最近 `days` 天的 `rows`，包含供应商、模型、响应次数、报告 token 次数及总量。`usage/provider` 查询当前已保存的 DeepSeek 或 OpenRouter 官方连接并返回计价单位 |
| `GET /metrics?days=all\|30\|7` | 返回当前账号的 `summary`、每日 `activity` 和 `models`。活跃日期按北京时间统计。Token 采用供应商回传数据，最多保留 90 天 |
| `GET /cost?days=all\|30\|7` | 按模型汇总调用与估算费用，返回 `rows`、`total_cny`、`unpriced_models` 与前端用的 `prices`。只统计有回传 token 的调用；未收录单价的模型标记 `priced=false`，不按 0 元计费 |
| `GET /memory`、`POST /memory`、`PATCH /memory/{id}`、`DELETE /memory/{id}`、`DELETE /memory` | 账号级长期记忆。`POST` 接受 `content`（1–500 字符）、可选 `kind`（`fact`/`preference`/`context`）与 `pinned`；超过 100 条返回 409 `MEMORY_LIMIT`。所有读写按账号隔离 |
| `GET /search?q=&count=6\|8\|10` | 免费搜索，合并 DuckDuckGo 即时回答与维基百科并按 URL 去重，返回 `results`、`providers` 与说明。每账号每天 60 次，超额 429 `SEARCH_LIMIT`；非法查询 400 `SEARCH_INVALID_QUERY` |
| `GET /workspaces?page=1` | 返回当前账号可访问的 Gitea 仓库及 `has_more`。每页最多 50 项 |
| `GET /workspaces/{repository_id}` | 查找侧栏选择的仓库。返回 `workspace`，无访问权限返回 404 |
| `POST /attachments` | multipart 重复字段 `files`，返回暂存元数据 |
| `GET /attachments/{id}`、`DELETE /attachments/{id}` | 当前账号下载或移除暂存文件 |
| `GET /conversations`、`POST /conversations` | GET 返回账号的 `conversations`，可选 `archived=1` 查询归档。POST 接受可选 `title`、`workspace_id`。分支以 `fork_from`、`before_turn_id` 指定来源，继承源工作区和选中轮次前的历史 |
| `GET /conversations/search?q=…` | 在当前账号的标题、用户消息和已保存的答复中按字面搜索，最多返回 30 个含匹配摘要的对话 |
| `GET /conversations/{id}`、`PATCH /conversations/{id}` | GET 返回 `workspace` 和按序的 `turns`，每轮含 `message`、`receipt` 和 `inherited`。PATCH 接受 `title`、`unread`、`archived`，首轮前也可更新 `workspace_id`。跨账号 ID 返回 404 |
| `POST /turns` | `request_id`（UUID）、`message`、`attachment_ids`，可带 `conversation_id`、`previous_turn_id`、`context`、`attachment_content`（布尔值）、`agent_mode`（`read_only`、`workspace`、`full`）、`web_search`（`auto`、`on`、`off`）和 `plan`（布尔值）。`plan: true` 时回执记录 `plan_mode: true`，本轮有效权限为 `read_only`。新工作台始终发送 `agent_mode`，仓库工具默认开启，设 `repository_content: false` 可对该轮关闭。省略 `agent_mode` 的旧客户端沿用原有建库和正文授权协议。重复发送同一请求返回已记录轮次，复用 ID 改请求内容返回 409 |
| `POST /turns/stream` | 请求体与 `POST /turns` 相同。接受后返回 `text/event-stream`。`status` 包含轮次 ID，`delta` 包含 `text`，`tool` 包含工具类型、状态和摘要，`receipt` 返回最终或已记录的回执，`error` 表示流内基础设施错误。读取心跳注释时可继续等待。重复请求可只返回 `receipt`，接受前的错误仍返回普通 JSON |
| `POST /turns/{id}/stop` | 记录当前账号对该轮的停止请求，可用返回回执或后续 GET 检查结果。已结束的轮次直接返回已有回执 |
| `GET /turns/{id}` 或 `GET /turns?request_id={id}` | 恢复当前账号的回执，重新核对其中的仓库访问权限 |
| `POST /turns/{id}/confirm` | `next_step.type` 为 `approve_action` 时，提交 `{"approval_id":"<UUID>","decision":"approve"}` 或 `"deny"`。操作预览见 `next_step.action`。如果还有下一项待确认，回执返回新的确认号。仅旧版待建库使用 `{"name":"目标仓库"}` |
| `GET /turns/{id}/diff?action=0` | `action` 为从零开始的操作序号。默认返回 `{"diff":"…"}`，加 `download=1` 下载原始字节，最多 1 MiB |

回执包含 `version`、`turn_id`、`status`、`summary`、`actions`、`next_step` 和 `tools`。普通文本答复保存在 `reply`。轮次状态包括 `processing`、`needs_input`、`needs_confirmation`、`succeeded`、`partial`、`stopped`、`cancelled`、`failed` 和 `unknown`。动作另有 `skipped`（依赖未完成）、`unavailable`（访问权发生变化）等状态。断开 SSE 后，已认领的轮次继续处理，可用原 `request_id` 查询。普通 JSON 接口对仍在处理的请求返回 HTTP 202。写入响应丢失时，回执标记待核实，需重新查询仓库。服务被中断的轮次保留已知结果，五分钟后可恢复为结果未知。

## 安装和检查

[Caddy、OAuth 和 systemd 启用及回退](deploy/README.md) · [配置模板](config.env.example)

本服务复用 C03 的 OAuth/PKCE、服务器会话、CSRF 和权限请求机制。独立的 OAuth 应用、Cookie、密钥和 `chat_auth` 数据库 schema 将聊天与 C03 会话隔离。现有 integration PostgreSQL 增加 `chat_*` 表，附件字节及元数据在同一事务内暂存。迁移幂等，不触及 Gitea 数据库。Gitea 28.3.0 实测普通账号建库所需 scope 为 `write:user write:repository`；账号级动作另需 `write:organization`（组织）与 `write:notification`（通知），工作台现在申请这四个范围。授权范围在登录时确定，已有会话需要重新登录一次才能使用新增的账号级写入；C03 保留原有只读 scope。

部署时运行 `flask --app chat.app migrate`。迁移为聊天生成的文件记录来源仓库，并从已有回执补齐仍在有效期内的文件。预览、下载和后续使用时按当前仓库权限重新核验。四种模型协议沿用原来的 Key，兼容网关如直接返回完整 JSON，工作台仍可正常处理。内置预设和自定义模型出站使用公网 HTTPS 443。发送凭据前检查 DNS 并固定连接 IP，同时验证 URL 中的证书名称。指向内网或本站的连接和 HTTP 重定向会被拒绝。

锁定依赖使用 [C03 requirements.lock](../c03/requirements.lock)。在仓库根目录运行下列命令，统一使用 Python 3.12 虚拟环境。运行 PostgreSQL 存储测试时，由操作者通过 `CHAT_TEST_DATABASE_URL` 指向独立测试库。

```sh
export PYTHONPATH=services/integration:services/integration/c03:services/integration/chat
python3 -m unittest discover -s services/integration/chat/tests -v
python3 -m unittest discover -s services/integration/c03/tests -v
python3 services/integration/chat/deploy/verify_real.py --help
```

浏览器联调脚本只启动隔离的回环监听实例和临时数据，使用 Gitea、PostgreSQL、Caddy、Chromium 及 HTTPS 模型协议替身。真实商业模型由持有有效 Key 的项目成员在已授权测试窗口用相同流程冒烟。
