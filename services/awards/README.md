# 珞珈开源获奖看板

## 使用

从主站导航打开「获奖看板」，从仓库的「获奖」标签或看板的「我的获奖」进入仓库申报。首次管理、举报或浏览仅登录可见的赛事时，需要通过 Gitea 授权获奖模块读取当前身份和仓库权限。应用授权有效期最多 30 分钟，模块的「退出」可立即注销该授权会话。

- **赛事方**在「赛事管理」创建届次，设置奖项名称、赛道及顺序。数字越小，展示层级越高。每届可配置受众、所需证明和指定审核人或共享审核组。
- **仓库方**可选择已发布的奖项并决定是否公开卡片。同届每个仓库占一个作品节点，每个不同奖项单独核验。自报后可另行提交官方公示链接、PDF 或图片证书。提交证明后，发布人收到站内提醒，审核人看到该届待办。
- **审核方**可通过、要求补材料、确认申报不实并填写下架理由。共享组成员领取后处理，成员资格变更后，系统把仍有效的待办退回共享队列。登录用户可以对展示中的记录举报。
- **访客**默认进入 3D 视图。拖动旋转赛事树，点头像打开作品详情，点背景赛事切换。场景最多同时展示四个背景赛事，可用届次下拉框访问全部可见赛事。奖项分层、赛道、已核验筛选和届次在 3D 与 2D 中共用。设备无法加载 3D 时自动切换 2D。
- **站点管理员**可以在「赛事管理」创建获奖单位和审核组，授予指定 Gitea 账号获奖模块内的发布或审核资格，安排跨单位审核，指定首屏推荐赛事。创建真实赛事及授予实际账号资格由站点管理员操作。

公开卡片只含作品展示名、头像、可见奖项及审核状态。仓库链接先由 Gitea 重新判断访问权限。赛事从仅登录改为公开时，仓库方需要重新确认已展示卡片的公开范围。私有仓库切换可见性时，可从原生确认弹窗进入获奖设置先撤榜，也可保留卡片并继续切换。

真实看板为空时可以打开 `/awards/?demo=1`。示例赛事和作品来自内置只读数据，不参与申报、核验或推荐。

## 接线与持久化

- `/awards/auth/login` 和 `/awards/auth/callback` 使用 Gitea OAuth 授权码、S256 PKCE、一次性 state 和独立会话。每次权限相关请求重新获取 Gitea 用户，仓库管理与仓库访问重新查原生 ACL。写操作需要同源 Origin 和 CSRF 凭证。
- `/awards/board.json` 返回允许访客看到的赛事和作品；`edition` 可指定届次，`verified=1` 筛选已核验，`demo=1` 切换到演示。私有 API 对缺少身份、无权限、不存在和并发冲突分别使用 401、403、404 和 409，同一个源提供页面及 JSON。
- 业务数据和受控证书文件存于独立 SQLite WAL 库，使用本机磁盘。此方案适合单台部署和多个同机 worker。状态转移、展示同意、待办生成及操作审计在同一个写事务中执行。证书最大 5 MB，原文件只作为附件从有权访问的路由下载。官方链接只在审核页面展示，由人打开。
- 前端复用主站 Logo、配色和字体。Three.js 以锁定版本在构建时打包，并同源提供；浏览器无需访问第三方 CDN。奖项与作品从 2D DOM 或 3D 场景的无障碍按钮进入同一个详情。

## 部署

1. 使用 Node 22 和 Python 3.12。在 `services/awards` 运行 `npm ci && npm run build`。部署包带上 `static/dist`。Python 镜像安装本目录 `requirements.lock`，提供 `flask` 和 `gunicorn` 入口。现站复用已有 Flask 运行镜像。
2. 准备只对 root 开放的 `INSTANCE_DIR/config`、`INSTANCE_DIR/backups`，以及属主为 `18095:18095`、权限为 0700 的 `INSTANCE_DIR/state`。在站点 Gitea 注册独立 confidential OAuth 应用，回调为 `https://站点/awards/auth/callback`。在相同受控内部网络下可用 `register_oauth.py` 一次性登记，`--email` 须符合现站限制。脚本使用受限专用账号持有应用，登记完撤销临时 PAT。配置文件 `config/runtime.env` 权限为 0600，只供 Docker 启动时读取。
3. 运行 `sh services/awards/run.sh RELEASE_DIR INSTANCE_DIR IMAGE EDGE_NETWORK`。容器以独立 UID 启动，只在内部代理网络绑定 8095。首次启动自动初始化业务库；后续启动检查数据库版本。
4. 当前平台用 `deploy.py` 将 `Caddy.fragment` 和 `footer.fragment` 合并到实际生效的文件。脚本保存原件和摘要、运行 Caddy 配置验证、重启 Caddy 与 Gitea，再通过已配置的站点 CA 检查首页、Gitea 健康、看板和构建产物。检查失败时恢复两份原件并重新验证主站。
5. 发布后用站点 CA 验证 `/awards/health.json`，浏览真实看板、演示看板和一个隔离测试仓库。真实赛事须经管理员配置后才可供用户申报。

常规备份用 SQLite 在线备份 API 或停服务后保存整个 `state` 目录。同步保存 root 专有的应用配置用于同机恢复。恢复时先停止获奖容器，使用同一版应用和配置读取还原后的独立数据库。撤销入口时，从最近一次部署备份中取出仅获奖的 Caddy 块和 footer 行，可反向移除并保留其他服务的新改动。核对差异、运行配置校验，随后重启 Caddy 和 Gitea。获奖状态与证明材料保留在业务库中，便于重新接入。

## 检查

```bash
python -m unittest discover -s services/awards/tests -v
npm --prefix services/awards ci
npm --prefix services/awards run build
node services/awards/tests/browser.cjs https://站点
```

`test_awards.py` 使用隔离 SQLite 和持久化服务，通过 Gitea 协议替身检查权限、状态、分派与公开同意。 `browser.cjs` 使用 Playwright 检查看板实际拖动、切换与 WebGL 回退。 `live_oauth.py` 在获准的线上实例使用随机命名的临时账号和私有仓库验证真实 Gitea OAuth 和原生入口，结束后删除该测试账号与仓库。
