# 珞珈开源 AI 聊天工作台

从 Gitea 首页打开 **AI 聊天**，用现有普通账号登录。工作台顶部可以随时 **返回主页**。在 **模型设置** 中选择供应商并填写个人 API Key。工作台会尝试读取该 Key 可见的模型目录，也可点击 **获取模型列表**。供应商没有开放目录时，仍可手填模型 ID。自定义服务可填写基地址和协议，支持 OpenAI Chat Completions、OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent。对带有固定请求路径的协议，也可以粘贴相匹配的完整接口地址。

顶部的 **桌面视图** 可打开 Copilot 工作区，随时可以切回简洁视图。桌面视图采用与参考产品一致的暖中性底、发丝分隔线和留白节奏：左侧栏自上而下是新对话、搜索、**进行中 / 已归档** 分段控件（右侧通知排序与工作区选择）和按 Gitea 仓库分组的会话列表，每行显示相对时间，当前会话以浅灰底高亮，底部的账号行打开模型设置。主区顶部一行是会话标题、当前 **Agent 权限模式** 药丸和 **对话 / 索引** 标签条；索引标签与右侧的索引按钮打开同一个抽屉，选中态由 `aria-selected` 驱动，窄屏下标签条隐藏、侧栏改为抽屉。输入框上方选择仓库，首条消息发送后该对话归入所选工作区。已有对话切换仓库时会打开新对话，保留此前历史。

桌面首页显示当前账号的会话数、消息、活跃记录、模型调用和供应商回传的 Token，用六张统计卡和一张 182 天活跃热力图呈现，卡片与图格按顺序淡入。输入区是单一圆角输入框，发送按钮固定在框内右下角：空输入时为圆形禁用态，生成中换成同尺寸的停止按钮。框下一行是附件、联网模式、Agent 权限三个轻量芯片，右侧是模型药丸和上下文环形指示；选择模型或查看上下文都不离开输入区。旁边的 **上下文** 显示当前草稿和近期续谈文字的估算，以及已知模型容量和本对话最近可用的实报输入。容量可由目录提供，或在设置中填写 `context_window_tokens`。桌面侧栏底部的 **宠物** 可选取 384 KiB 以内、最大 512 × 512 的 GIF、PNG 或 WebP，文件只保存在当前浏览器，显示在输入框右上方。

参考皮肤只提供浅色一套：桌面视图固定按浅色渲染（不跟随系统深色主题，避免只换一半颜色），简洁视图仍跟随系统主题。

界面动效只做状态提示，不做装饰性循环：新的一轮对话淡入上移 5px，流式正文末尾显示 1px 光标，工具进行中沿用三点呼吸，下拉面板与对话框以 160–180ms 缩放淡入，会话行、标签和芯片的底色在 120–140ms 内过渡。系统开启减少动态效果时，这些动画与悬停位移全部关闭。

两个视图使用同一个账号、模型和对话，视图选择保存在当前浏览器。新对话在第一条消息发出时保存，之后可以打开、重命名、标记未读或归档。归档区可以恢复对话。每个账号可同时保留 100 个未归档对话，每个对话最多 100 轮。旧浏览器回执可以继续在原浏览器中查看。已保存的消息支持 **编辑** 和 **撤回到这里**，两者都会新建分支，把该条消息放回输入框。

模型回复通过 SSE 逐段显示，工具开始、完成及最终回执也在同一个连接中送达。点 **停止** 后，工作台会在下一次收到模型数据或开始后续步骤前检查停止状态，正在执行的操作会核实并保留结果。刷新或断网后可以取回已保存的回执。回复正文、澄清问题和行动计划由同一个模型生成，浏览器收到答复正文和工具状态，回执在完整计划校验完成后生成。

桌面视图还内置了四个不需要额外部署的能力，入口在左侧栏与「费用明细」：

- **记忆系统**：手动维护的事实、偏好和背景（最多 100 条、单条 500 字符）。每轮按「置顶优先、最近优先」最多发送 20 条 / 2000 字符，界面会显示实际注入量；平台不会从对话里自动抽取记忆。
- **免费搜索**：DuckDuckGo 即时回答与维基百科，无需配置 Key，每个账号每天 60 次，只覆盖摘要与百科条目；需要全网结果时仍要配置搜索服务。
- **费用明细**：按供应商回传的 token 与维护的单价表估算，单轮回执下方显示「本轮费用 ≈ ¥…」，面板给出按模型的调用次数与估算合计。单价默认沿用 DeepSeek 官方定价页与 dsh-cost-meter 价目快照（MIT，2026-11-05），按 `CHAT_USD_CNY`（默认 7.2）折算人民币；可用 `CHAT_PRICE_TABLE` 指向 `[["模型前缀", "输入单价 USD", "输出单价 USD"], …]` 覆盖。估算不含峰谷价、缓存折扣与长上下文加价，**不是账单**。
- **上下文洞察 / 轨迹 / 画廊**：分别展示本轮请求的上下文构成、每轮的工具与动作时间线、对话里的附件；都是既有数据的不同视图，不额外存储。

设置页的 **JSON** 可导入、编辑及复制连接配置。可用 `"request_options": {"temperature": 0.3}` 等配置调整生成参数，具体字段取决于协议和模型。复制的配置不会包含密钥。保存时，只有供应商、地址、协议和认证都一致才可继续使用原模型 Key。搜索服务更换时需重新填写其 Key。**用量** 显示最近 30 天工作台接受的模型响应次数及上游报告的 token，保留 90 天。独立搜索用量未计入。使用 DeepSeek 或 OpenRouter 官方接口时，可另查 DeepSeek 账户余额或 OpenRouter 当前 Key 的用量和额度。

- 上传文件后，在发送区保留「读取附件内容并发给所选模型」即可让模型读取并总结文件。支持 UTF-8、带 BOM 的 UTF-16、GB18030 文本，以及 DOCX、XLSX、PPTX 的文字内容。单文件读取上限 2 MiB，每次读取最多 8000 字符。取消勾选仍可暂存和关联文件。PDF、图片和旧版 Office 二进制文件可暂存和下载。
- 「自动联网」让模型按任务决定是否搜索，「本轮搜索」先查再答，「关闭联网」在该轮关闭网页工具。OpenAI、Anthropic、DeepSeek 官方连接可用同一个模型 Key 搜索。自定义网关可选 OpenAI、Anthropic、DeepSeek、Brave、Tavily、Exa、Firecrawl、Parallel 或 Perplexity，填写对应搜索服务的 Key。搜索词须来自本轮输入。支持网页读取的后端可读取本轮输入或搜索结果中的公开链接。来源随结构化回执返回。[OpenAI Web Search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Anthropic Web Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) · [DeepSeek 搜索和网页读取](https://api-docs.deepseek.com/guides/search/)
- 发送「找 GitHub 上 README 提到 vector database、Star 较多的公开仓库」或「列一下 GitHub Star 最高的公开仓库」。结果卡包含仓库链接、Star 数、分支和简介，并标出 GitHub 返回的部分结果。关键词来自当前消息。此工具在允许联网时可用，使用 GitHub 的公开索引，无需另配 GitHub Key。[GitHub 仓库搜索 API](https://docs.github.com/en/rest/search/search) · [README 搜索](https://docs.github.com/en/search-github/searching-on-github/searching-for-repositories#search-based-on-the-contents-of-a-repository)
- 发送「列出我的仓库」「看看刚才那个仓库有哪些分支」「比较刚才那个仓库的 base 和 main」。比较将两端解析为提交 ID，默认显示变更文件及增删行数。原始 Diff 可以展开或下载。
- 发送「读取这个项目的 README 并总结」或指定 `所有者/仓库`。助手可按任务读取当前账号有权访问的公开和私有仓库目录、普通文本文件，并生成可下载的报告或补丁草稿。读取得到具体提交和文件版本。单文件上限 128 KiB，分段读取。疑似密钥、二进制、符号链接、子模块和 LFS 指针会被过滤。草稿暂存 24 小时。
- 对话侧栏可以定位消息和执行过的步骤。操作卡可以复制文本和 JSON，整轮也有结构化 JSON 回执。选择 **新对话** 清空输入区和续谈上下文，已有对话留在历史侧栏。

每轮最多四次工具调用和四个最终平台动作，其中最多一次建库。模型可先读附件、查网页和查仓库，再发出平台动作。上一轮出现多个仓库时，请指定 `所有者/仓库`。每页最多展示 20 个仓库，单次最多展示 20 个分支或 10 条近期提交。单次上传最多 5 个文件、合计 10 MiB。每个账号最多保留 100 个有效附件、合计 50 MiB。全站最多暂存 5000 个文件、合计 1 GiB，已到期的文件在清理前仍计入全站额度。

选定模型会收到本轮消息、最多六条对话中的近期消息、必要元数据、账号在记忆系统里维护的条目（最多 20 条 / 2000 字符），以及本轮实际读取的已授权附件、仓库正文和工具结果。搜索服务只接收本轮查询词或待取的公开 URL，并使用自身的凭据。已登录账号的对话历史保存在平台，包括用户消息、模型答复、处理状态和来源链接。工具读取的附件、仓库和网页正文只直接进入本轮工具上下文。搜索或查看由仓库工具生成的历史答复时，会重新核对仓库访问权。原始 Diff 和 Gitea 授权凭据留在平台侧。

## Agent 权限与仓库操作

**只读** 是工作台默认模式。**工作区读写** 允许修改本对话指定的仓库。**完整权限** 允许在当前账号的 Gitea 权限内操作多个仓库，并执行建库或仓库管理。完整权限下可在指令中直接写 `所有者/仓库`。三个模式都允许按需读取账号可访问的仓库。浏览器按账号记住选择，每次发送把当前模式绑定到本轮。具体远端变更在操作卡上确认。

- 可以创建私有仓库、从已核实的提交创建分支、添加或修改或删除文本文件，并一次性提交并推送到分支。单次提交最多 6 个文件、合计 24 KiB。已有仓库的默认分支和受保护分支通过合并请求处理。空仓库支持首次提交。Gitea 写入后回读提交和分支。如果并发改变了分支父节点，回执保留可观察的提交并显示待核实。
- 选择仓库并使用 **工作区读写**，或在 **完整权限** 下直接说「请在 `所有者/仓库` 中把 `config.yaml` 改为 `enabled: true`」。工作台可以创建和改写普通文本文件，文件名可以没有扩展名。简单的明确指令可直接出审批卡。空仓库直接提交，已有仓库默认创建功能分支、提交并开合并请求。创建遇到同名文件时，可以明确要求修改原文件。
- 图片、PDF、Office 文档、音视频或压缩包等可以按原始字节新增和替换。上传一份文件后，可说「请在 `所有者/仓库` 中用附件替换 `assets/logo.png`」。单次附件提交最多 10 MiB。高级操作支持最多 16 KiB 的 Base64 内容，也可按明确的偏移量替换字节区间。确认卡会列出路径、原 blob ID、字节数及 SHA-256。格式专用的语义编辑需对应的编辑器，Git LFS、符号链接和子模块需通过相应 Git 工具处理。
- 可以创建同仓库合并请求。最终合并依赖 C08 受信写入适配器。适配器尚未在生产启用时，回执显示门禁不可用。[C08 当前可运行边界](../c08/README.md#当前可运行边界)
- 仓库管理员可修改简介和网站地址，以及授予或撤销直接协作者的读写权限。组织继承权限、仓库可见性、所有者和管理员授权、分支保护设置由现有管理入口处理。
- 在工作台说「在当前仓库运行 `test.yml`」或「运行 `deploy.yml` 并给我运行链接」，可触发该仓库自己的 Gitea Actions 工作流。工作流需要声明 `workflow_dispatch`。省略分支时可用默认分支，必要时先列出仓库工作流。工作台按当前账号的仓库权限提交任务，沿用一次确认，回执提供运行编号和日志链接。工作台还可查询提交的 CI 状态，或检查 Diff 文本。
- 议题与合并请求都能在对话里完成：列出、读取（含最近评论和评审）、创建、评论、关闭或重开；合并请求还能提交「批准」「请求修改」或普通评审评论。设置标签前会先查询仓库标签，不存在的标签不会发送写入请求。
- 合并请求可由工作台直接合并：确认后按压缩合并（squash）执行，并回读合并状态与目标分支指向。合并前只核对合并请求状态和分支，不再要求 C08 受信门禁的审批与检查绑定。
- 账号级动作不需要工作区：读取资料，查看和增删 SSH 公钥，查看和删除访问令牌，查看通知并标记已读，查看星标仓库并加/取消星标，查看和创建组织，更新昵称、简介、所在地和网址。写操作只在 **完整权限** 下可用，并要求一次确认。访问令牌只显示名称、范围和签发时间，不显示令牌内容。
- 站内搜索 `search_platform` 覆盖仓库、账号、议题与合并请求三类，结果来自平台自身索引；仓库与账号搜索受当前账号可见范围限制。
- 可以列出和创建发布，标签必须已在仓库中存在。完整权限下还能派生仓库或删除整个仓库；删除会先核对管理员权限，执行后回读确认仓库已无法访问。
- 仓库内的长尾接口用 **读取仓库接口** 与 **调用仓库接口** 覆盖：前者只读，例如 `milestones`；后者可发 POST、PATCH、PUT、DELETE。两者都限定在仓库内路径，不能读写 `contents` 与 `git` 路径（文件内容仍走仓库文件工具，避免绕过密钥路径过滤），写操作同样需要一次确认。
- Gitea 接收任务后由仓库关联的 Runner 领取。仓库维护者可在 **仓库设置 → Actions → Runners** 获取仓库级注册令牌，在独立执行机器上注册容器 Runner。CI、测试和发布步骤由仓库工作流定义。部署工作流使用仓库所有者配置的目标及 secrets。[Gitea 工作流派发](https://docs.gitea.com/api/operations/actions-dispatch-workflow/) · [Gitea Runner 注册](https://docs.gitea.com/runner/registration/)

待批准操作有独立确认号和 15 分钟有效期。服务端保存完整请求并在确认后重新读取当前权限和关键目标状态，确认号只能使用一次。拒绝操作会取消它及后续步骤，之前已确认且成功的操作仍留在回执中。

## 界面（Claude 风格工作台）

工作台外壳按 DSH 搭配 dsh-claude-style 的实际渲染重建，`chat/static/dsh.css` 是这一层：

- **侧栏 270px**：品牌（米字花标）、新会话 / 搜索 / 插件 / 自动化任务 / 更多、工作区分组标题、按工作区分组的会话列表、底部账户行；窄屏改成抽屉。
- **主区头部**：会话标题、模式胶囊、对话/轨迹/上下文/画廊标签（选中项带鲑色下划线）、会话菜单与右侧索引浮层。
- **对话列 760px 居中**：用户消息右对齐气泡（`#F4F2F3`）与下方编辑/撤回图标；回执标题行（摘要 + 分隔线，成功状态不占位）；Markdown 正文（标题、列表、任务清单、表格、代码块带语言标签与复制定时反馈、引用、行内代码）；工具卡、动作卡、待确认卡；回执底部动作行与用量。
- **就绪页**：花标标题 + 用量面板（概览/模型、全部/30 天/7 天、六格统计、热力图），输入框上方是项目与模式胶囊。
- **动效**：新回合淡入、状态点呼吸、侧栏/索引抽屉滑入、统计格依次入场；`prefers-reduced-motion` 下全部关闭。

## 输入框（Claude 风格）

输入框按 DSH（DeepSeek Harness）在 claude-style 主题下的实测样式重建：825px 卡片、
14px 圆角、`#D5D5D4` 细描边，附件缩略图在输入行上方，工具条在卡片下方，会话统计居中。
样式在 `chat/static/composer.css`，交互在 `chat/static/composer.js`，宠物在
`chat/static/mascot.js`。

| 控件 | 作用 | 存储 |
| --- | --- | --- |
| 目标模式 | AI 控制电脑 / 只改工作区 / 只对话 | `chat_composer_settings` |
| 权限 | 只读 / 工作区读写 / 完全权限，与 `agent_mode` 双向同步 | `chat_composer_settings` |
| 计划模式 | 强制只读，并要求模型只给分步计划 | `chat_composer_settings`，随轮次记入回执 `plan_mode` |
| 推理深度 | Minimal/Low/Medium/High/Max，随请求作为 `reasoning_effort` 指令下发 | `chat_composer_settings` |
| 模型 | 复用模型配置对话框；右侧 tag 显示上下文窗口（千 Token） | 模型配置 |
| 上下文圆环 | 草稿与续谈文本占模型容量的比例，点开看明细 | 前端估算 |
| 附件 | 选择或直接粘贴，图片显示缩略图 | `chat_attachments` |
| 压缩上下文 | 把较早的轮次压成本地摘要，后续提问带上摘要 | `chat_conversations.compacted` |
| 宠物 | 螃蟹 / Deepy / 鲸鱼少女 / 不显示，也可换成自己的 GIF | `chat_composer_settings`（自定义图片只存本地） |

新增接口：

- `GET|PUT /platform/api/v1/chat/composer`：读取与局部更新输入框设置，PUT 只接受
  `effort`、`plan`、`target`、`permission`、`pet` 五个字段。
- `GET /platform/api/v1/chat/attachments/<id>/preview`：按文件头返回图片预览；非图片返回
  `NOT_AN_IMAGE`（415）。
- `GET /platform/api/v1/chat/conversations/<id>/stats`：本会话累计输入/缓存/输出 Token、
  缓存命中率与费用估算，附带当前压缩状态。
- `POST|DELETE /platform/api/v1/chat/conversations/<id>/compaction`：生成或取消本地压缩摘要，
  少于 5 轮时返回 `NOTHING_TO_COMPACT`（409）。

需要说明的边界：

- “AI 控制电脑”在自托管平台上没有执行桌面操作的通路，选择它时按“只改工作区”处理，
  界面上如实标注。
- 推理深度目前作为 `reasoning_effort` 放进模型请求载荷；是否真正生效取决于所接模型服务，
  没有做协议层的换算。
- 上下文压缩是**本地确定性摘要**，不调用模型，因此不额外计费；摘要按序号保留每轮的
  用户诉求与助手结论。
- 会话用量里的 `cached_tokens` 只在模型服务回传缓存用量时才有值（DeepSeek 的
  `prompt_cache_hit_tokens`、Anthropic 的 `cache_read_input_tokens`、OpenAI 的
  `prompt_tokens_details.cached_tokens`），否则命中率显示为空。

## 与 GitHub CLI 的能力对照

工作台的目标是让用户不打开网页、不安装 `gh` 也能完成日常协作。下表按 `gh` 的命令组列出当前覆盖范围；「部分」表示主流程可用，但仍有明确缺口。

| gh 命令组 | 工作台 | 覆盖与缺口 |
| --- | --- | --- |
| `gh auth` | 部分 | 用现有平台账号 OAuth 登录；可查看和删除访问令牌、增删 SSH 公钥；签发新令牌需要密码再验证，仍在账号设置页完成 |
| `gh repo` | 部分 | 创建（私有）、列出、查看分支与提交、改简介与网站、派生、删除；不能重命名、转移、归档、改默认分支或可见性 |
| `gh issue` | 是 | 列表、查看、创建、评论、关闭或重开、设置标签 |
| `gh pr` | 是 | 列表、查看、创建、评论、评审、关闭或重开、压缩合并 |
| `gh release` | 部分 | 列表、创建；不能上传附件、编辑或删除 |
| `gh workflow` / `gh run` | 部分 | 列工作流、触发；不能查看、取消或重跑运行 |
| `gh label` / `gh milestone` | 部分 | 标签可列出并在议题上使用；创建与修改走通用接口 |
| `gh search` | 部分 | 站内搜索仓库、账号、议题与合并请求；GitHub 公开仓库搜索另有一个工具 |
| `gh api` | 是 | `read_api` / `call_api` 覆盖仓库内其余接口；`read_account_api` / `call_account_api` 覆盖账号级接口，写操作需要一次确认 |
| `gh gist`、Pages、Codespaces、Discussions、Sponsors | 无 | 平台没有等价产品能力，不设空壳入口 |

每轮最多四个平台动作；评论、评审、合并、发布、派生、删除、账号写入和通用写接口都会先给出确认卡，确认时显示方法、路径和请求体。议题关闭与重开、合并请求关闭、标签变更、密钥与令牌删除、资料更新都会和确认时的状态比对，目标在这期间发生变化时返回「需要重新读取」，不会盲写。

## 与参考项目的功能差距

| 参考功能 | 当前工作台覆盖范围 |
| --- | --- |
| CC Switch 供应商切换、模型发现和原始配置 | 供应商目录、模型发现、可编辑的工作台 JSON，以及每个账号一个正在使用的连接。桌面客户端的多配置同步、订阅 OAuth 和本机配置文件管理仍有差距。 [CC Switch 供应商配置](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/2-providers/2.1-add.md) |
| CC Switch 用量、额度和订阅查询 | 30 天工作台调用汇总。可查 DeepSeek 账户余额及 OpenRouter Key 用量。其他供应商的组织账单、账户额度和订阅状态未接入。 [DeepSeek 余额接口](https://api-docs.deepseek.com/api/get-user-balance/) · [OpenRouter Key 用量](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key) |
| DeepSeek Harness 的任务与工具执行 | 工作台采用对话、工具状态、动作和文件回执布局。支持搜索、仓库文件读取、附件分析、建库、比对版本和生成文件。Harness 的终端、分支工作副本、插件和持续任务依赖独立运行环境。 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) |
| DSH Claude Style 的桌面交互 | 已对齐暖中性视觉、侧栏分段控件与相对时间、标题行模式药丸和标签条、单框输入区与圆形发送、用量卡片与活跃热力图，以及淡入、流式光标、面板缩放等状态动效。记忆系统、免费搜索、费用明细与上下文/轨迹/画廊视图已按平台能力原生实现（插件本身是 Cordis/Node 包，只能复用其数据与设计，不能直接装载）。仍不复制上游品牌标识与开机动效；自动化任务（定时执行）与「编队」（多智能体协作）没有对应后端，不设空壳入口。插件的主题引擎、专有字体和角色素材依赖上游。 [DSH Claude Style](https://github.com/Nwflower/dsh-claude-style/blob/master/README.en.md) |
| Hermes 的工具和提供方设置 | 工作台配置模型及搜索各自的凭据，提供网页搜索与部分后端的网页读取。浏览器控制、消息渠道、计划任务与其他外部工具未集成。 [Hermes 网页工具](https://hermes-agent.nousresearch.com/docs/user-guide/features/web-search) |

## 接口与状态

聊天 API 位于 `/platform/api/v1/chat`。使用同站会话 Cookie。修改请求需要正确的 `Origin` 和 `X-CSRF-Token`，令牌从 `GET /session` 获取。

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
| `POST /attachments` | multipart 重复字段 `files`，返回暂存元数据 |
| `GET /attachments/{id}`、`DELETE /attachments/{id}` | 当前账号下载或移除暂存文件 |
| `GET /conversations`、`POST /conversations` | GET 返回账号的 `conversations`，可选 `archived=1` 查询归档。POST 接受可选 `title`、`workspace_id`。分支以 `fork_from`、`before_turn_id` 指定来源，继承源工作区和选中轮次前的历史 |
| `GET /conversations/search?q=…` | 在当前账号的标题、用户消息和已保存的答复中按字面搜索，最多返回 30 个含匹配摘要的对话 |
| `GET /conversations/{id}`、`PATCH /conversations/{id}` | GET 返回 `workspace` 和按序的 `turns`，每轮含 `message`、`receipt` 和 `inherited`。PATCH 接受 `title`、`unread`、`archived`，首轮前也可更新 `workspace_id`。跨账号 ID 返回 404 |
| `POST /turns` | `request_id`（UUID）、`message`、`attachment_ids`，可带 `conversation_id`、`previous_turn_id`、`context`、`attachment_content`（布尔值）、`agent_mode`（`read_only`、`workspace`、`full`）和 `web_search`（`auto`、`on`、`off`）。新工作台始终发送 `agent_mode`，仓库工具默认开启，设 `repository_content: false` 可对该轮关闭。省略 `agent_mode` 的旧客户端沿用原有建库和正文授权协议。重复发送同一请求返回已记录轮次，复用 ID 改请求内容返回 409 |
| `POST /turns/stream` | 请求体与 `POST /turns` 相同。接受后返回 `text/event-stream`。`status` 包含轮次 ID，`delta` 包含 `text`，`tool` 包含工具类型、状态和摘要，`receipt` 返回最终或已记录的回执，`error` 表示流内基础设施错误。读取心跳注释时可继续等待。重复请求可只返回 `receipt`，接受前的错误仍返回普通 JSON |
| `POST /turns/{id}/stop` | 记录当前账号对该轮的停止请求，可用返回回执或后续 GET 检查结果。已结束的轮次直接返回已有回执 |
| `GET /turns/{id}` 或 `GET /turns?request_id={id}` | 恢复当前账号的回执，重新核对其中的仓库访问权限 |
| `POST /turns/{id}/confirm` | `next_step.type` 为 `approve_action` 时，提交 `{"approval_id":"<UUID>","decision":"approve"}` 或 `"deny"`。操作预览见 `next_step.action`。如果还有下一项待确认，回执返回新的确认号。仅旧版待建库使用 `{"name":"目标仓库"}` |
| `GET /turns/{id}/diff?action=0` | `action` 为从零开始的操作序号。默认返回 `{"diff":"…"}`，加 `download=1` 下载原始字节，最多 1 MiB |

回执包含 `version`、`turn_id`、`status`、`summary`、`actions`、`next_step` 和 `tools`。普通文本答复保存在 `reply`。轮次状态包括 `processing`、`needs_input`、`needs_confirmation`、`succeeded`、`partial`、`stopped`、`cancelled`、`failed` 和 `unknown`。动作另有 `skipped`（依赖未完成）、`unavailable`（访问权发生变化）等状态。断开 SSE 后，已认领的轮次继续处理，可用原 `request_id` 查询。普通 JSON 接口对仍在处理的请求返回 HTTP 202。写入响应丢失时，回执标记待核实，需重新查询仓库。服务被中断的轮次保留已知结果，五分钟后可恢复为结果未知。

## 安装和检查

[Caddy、OAuth 和 systemd 启用及回退](deploy/README.md) · [配置模板](config.env.example)

本服务复用 C03 的 OAuth/PKCE、服务器会话、CSRF 和权限请求机制。独立的 OAuth 应用、Cookie、密钥和 `chat_auth` 数据库 schema 将聊天与 C03 会话隔离。现有 integration PostgreSQL 增加 `chat_*` 表，附件字节及元数据在同一事务内暂存。迁移幂等，不触及 Gitea 数据库。Gitea 28.3.0 实测普通账号建库所需 scope 为 `write:user write:repository`；账号级动作另需 `write:organization`（组织）与 `write:notification`（通知），工作台现在申请这四个范围。授权范围在登录时确定，已有会话需要重新登录一次才能使用新增的账号级写入；C03 保留原有只读 scope。

升级时先运行 `flask --app chat.app migrate`。本次迁移新增对话和轮次关联表及停止字段，保留旧回执和已加密的模型及搜索 Key。四种模型协议沿用原来的 Key，兼容网关如直接返回完整 JSON，工作台仍可正常处理。内置预设和自定义模型出站使用公网 HTTPS 443。发送凭据前检查 DNS 并固定连接 IP，同时验证 URL 中的证书名称。指向内网或本站的连接和 HTTP 重定向会被拒绝。

锁定依赖使用 [C03 requirements.lock](../c03/requirements.lock)。在仓库根目录运行下列命令，统一使用 Python 3.12 虚拟环境。运行 PostgreSQL 存储测试时，由操作者通过 `CHAT_TEST_DATABASE_URL` 指向独立测试库。

```sh
export PYTHONPATH=services/integration:services/integration/c03:services/integration/chat
python3 -m unittest discover -s services/integration/chat/tests -v
python3 -m unittest discover -s services/integration/c03/tests -v
python3 services/integration/chat/deploy/verify_real.py --help
```

浏览器联调脚本只启动隔离的回环监听实例和临时数据，使用 Gitea、PostgreSQL、Caddy、Chromium 及 HTTPS 模型协议替身。真实商业模型由持有有效 Key 的项目成员在已授权测试窗口用相同流程冒烟。
