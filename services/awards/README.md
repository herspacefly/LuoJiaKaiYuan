# 珞珈开源获奖看板

## 使用

从主站导航打开「获奖看板」。在仓库的「获奖」标签可以直接选赛事与奖项、上传证书或填写官方公示链接，并在同一对话框中继续填报其他赛事。提交后立刻进入该届赛事审核人员的「获奖待办」，申报状态及补交证明入口也显示在仓库对话框内。需要更正奖项或设置看板展示时，可从「管理已申报奖项」或看板的「我的获奖」进入。

主站已登录时，获奖页面会自动接续 Gitea 会话，并在授权完成后返回原页面。站点启用一方授权后，普通账号首次进入可直接接续。配置关闭或账号需要单独授权时，按 Gitea 的提示继续。访客可直接浏览公开赛事。应用授权会话最多持续 30 分钟。账号核对失败时，页面提供重试、刷新和重新连接的入口。 [站内登录配置](../../infra/platform/gitea-first-party-oauth/README.md)

- **赛事方**在「赛事管理」创建届次，设置奖项名称、赛道及顺序。数字越小，展示层级越高。每届可配置受众、所需证明和指定审核人或共享审核组。创建届次时，先选所属单位，再从该单位具备审核资格的成员中选择初始审核人。
- **仓库方**可选择已发布的奖项并决定是否公开卡片。同届每个仓库占一个作品节点，每个不同奖项单独核验。自报后可另行提交官方公示链接、PDF 或图片证书。提交证明后，发布人收到站内提醒，审核人看到该届待办。
- **审核方**可通过、要求补材料、确认申报不实并填写下架理由。共享组成员领取后处理，成员资格变更后，系统把仍有效的待办退回共享队列。登录用户可以对展示中的记录举报。
- **访客**默认进入 3D 荣誉星图。左键或单指自由旋转，滚轮缩放，右键平移，双指缩放和平移。点击项目头像可查看完整奖项，点击背景群落会平滑切换届次。「全景」适配当前年份范围内的赛事群落，「重置视角」回到当前届次。左侧支持搜索赛事、年份和奖项筛选，3D 与 2D 共用选择。设备无法加载 3D 时自动切换 2D。
- **站点管理员**可以在「赛事管理」创建获奖单位和审核组，授予指定 Gitea 账号获奖模块内的发布或审核资格，安排跨单位审核，指定首屏推荐赛事。创建真实赛事及授予实际账号资格由站点管理员操作。

公开卡片只含作品展示名、头像、可见奖项及审核状态。仓库链接先由 Gitea 重新判断访问权限。赛事从仅登录改为公开时，仓库方需要重新确认已展示卡片的公开范围。私有仓库切换可见性时，可从原生确认弹窗进入获奖设置先撤榜，也可保留卡片并继续切换。

真实看板为空时可以打开 `/awards/?demo=1`。示例赛事和作品来自内置只读数据，不参与申报、核验或推荐。

## 接线与持久化

- `/awards/auth/login` 和 `/awards/auth/callback` 使用 Gitea OAuth 授权码、S256 PKCE、一次性 state 和独立会话。每次权限相关请求重新获取 Gitea 用户，仓库管理与仓库访问重新查原生 ACL。写操作需要同源 Origin 和 CSRF 凭证。HTML 页面使用 same-origin Referrer-Policy，浏览器提交本站表单时会保留来源，打开站外公示链接时不会发送来源页面地址。
- `GET /awards/repository/<id>/application.json` 提供可申报奖项、仓库记录和 CSRF 值。仓库对话框使用同一路径的 multipart POST 提交作品名、奖项和证明。两种请求的 `X-Luojia-Account` 都必须与获奖服务会话相同，且账号仍须满足仓库管理权限。申报、证明和审核待办在同一事务内写入，失败后可修正重试；成功返回 201，重复申报返回 409。仓库内提交只进入审核流程，用户可在原有获奖管理页设置公开展示。
- `/awards/board.json` 返回允许访客看到的赛事和作品；`edition` 可指定届次，`verified=1` 筛选已核验，`demo=1` 切换到演示。左侧统计按访客可见的全部已上榜记录计算。赛事按赛事 ID 去重，获奖仓库按仓库 ID 去重，首档奖项按该届配置的最优顺序计算，分赛道场景分别计算。正式赛事使用已有的单位、日期和布局展示信息。私有 API 对缺少身份、无权限、不存在和并发冲突分别使用 401、403、404 和 409，同一个源提供页面及 JSON。
- 业务数据和受控证书文件存于独立 SQLite WAL 库，使用本机磁盘。此方案适合单台部署和多个同机 worker。状态转移、展示同意、待办生成及操作审计在同一个写事务中执行。证书最大 5 MB，原文件只作为附件从有权访问的路由下载。官方链接只在审核页面展示，由人打开。
- 前端复用主站 Logo、配色和字体。Three.js 以锁定版本在构建时打包，并同源提供；浏览器无需访问第三方 CDN。Three.js TrackballControls 支持越过相机上下极点。粒子、线段和头像采用批量绘制，头像使用同源纹理图集，视景静止后停止绘制。桌面和低性能模式分别最多绘制当前届次前 128 和 72 个项目节点，同一届次符合筛选的所有作品仍可在侧栏和 2D 列表分页浏览。

## 部署

1. 使用 Node 22 和 Python 3.12。在 `services/awards` 运行 `npm ci && npm run build`。部署包带上 `static/dist`。Python 镜像安装本目录 `requirements.lock`，提供 `flask` 和 `gunicorn` 入口。现站复用已有 Flask 运行镜像。
2. 准备只对 root 开放的 `INSTANCE_DIR/config`、`INSTANCE_DIR/backups`，以及属主为 `18095:18095`、权限为 0700 的 `INSTANCE_DIR/state`。在站点 Gitea 注册独立 confidential OAuth 应用，回调为 `https://站点/awards/auth/callback`。在相同受控内部网络下可用 `register_oauth.py` 一次性登记，`--email` 须符合现站限制。脚本使用受限专用账号持有应用，登记完撤销临时 PAT。配置文件 `config/runtime.env` 权限为 0600，只供 Docker 启动时读取。
3. 运行 `sh services/awards/run.sh RELEASE_DIR INSTANCE_DIR IMAGE EDGE_NETWORK`。容器以独立 UID 启动，只在内部代理网络绑定 8095。首次启动自动初始化业务库；后续启动检查数据库版本。
4. 当前平台用 `deploy.py` 将 `Caddy.fragment` 和 `footer.fragment` 合并到实际生效的文件。脚本保存原件和摘要、运行 Caddy 配置验证、重启 Caddy 与 Gitea，再通过已配置的站点 CA 检查首页、Gitea 健康、看板和构建产物。检查失败时恢复两份原件并重新验证主站。
5. 发布后用站点 CA 验证 `/awards/health.json`，浏览真实看板、演示看板和一个隔离测试仓库。真实赛事须经管理员配置后才可供用户申报。

全站 AI 侧栏复用主站提供的 `/assets/css/luojia-assistant.css`、`/assets/js/luojia-assistant.js` 和同源聊天面板。主站先发布这些资源，再更新获奖模块。仓库申报页交给侧栏的上下文只有通过当前账号访问检查的仓库 ID。

开启工作台内的获奖申报和核验指令时，在获奖服务配置 `AWARDS_ASSISTANT_LINK_KEY`，在聊天配置
`CHAT_AWARDS_LINK_KEY`。两端使用同一随机 32 字节小写十六进制密钥。端点以当前 Gitea 授权核对
仓库管理或赛事审核资格，写请求必须携带已确认的奖项或待办状态。

常规备份用 SQLite 在线备份 API 或停服务后保存整个 `state` 目录。同步保存 root 专有的应用配置用于同机恢复。恢复时先停止获奖容器，使用同一版应用和配置读取还原后的独立数据库。撤销入口时，从最近一次部署备份中取出仅获奖的 Caddy 块和 footer 行，可反向移除并保留其他服务的新改动。核对差异、运行配置校验，随后重启 Caddy 和 Gitea。获奖状态与证明材料保留在业务库中，便于重新接入。

## 检查

```bash
python -m unittest discover -s services/awards/tests -v
node --test services/awards/tests/session-handoff.cjs
node --test services/awards/tests/native-repository.cjs
npm --prefix services/awards ci
npm --prefix services/awards run build
node services/awards/tests/browser.cjs https://站点
AWARDS_DIAGNOSTICS=1 node services/awards/tests/browser.cjs http://127.0.0.1:18955
```

`test_awards.py` 使用隔离 SQLite 和持久化服务，通过 Gitea 协议替身检查权限、状态、分派与公开同意。`native-repository.cjs` 在 Chromium 里使用服务替身检查仓库内的登录接续、链接和证书提交、多赛事记录和键盘焦点。`browser.cjs` 使用 Chromium 检查看板实际拖动、切换与 WebGL 回退。启用诊断时构建只用于测试的镜头和渲染探针，验证水平旋转、越过极点、触摸手势与容量限制。`live_oauth.py` 在获准的线上实例使用随机命名的临时账号和私有仓库验证真实 Gitea OAuth 和原生入口，结束后删除该测试账号与仓库。
