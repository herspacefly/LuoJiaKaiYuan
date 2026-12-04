# “珞珈开源”榜题评分细则核对（2026-12-04）

对象：`https://121.199.46.119:18443/` 与当前 `main` 源码。依据为《“珞珈开源”榜题成果评分细则》10 个基础评分点（每项 10 分，合计 100）及 10 分附加分。本文只记录本次实际检查；未运行的项目明确写“未运行”。

## 一、结论

本次修复前，按细则逐项核对约为 **82–86 分**，主要缺口是：

- 第 4 项只有“提交→审核→公开”两段，没有分团委、分党委、原创者和分支更新审核；
- 第 7 项只有普通用户与站点管理员，没有分团委/分党委审核角色；
- 第 1 项首页没有下载量、收藏量排行，匿名首页也没有近期推荐仓库；
- 现役首页 React 源码未入库，无法仅凭 `main` 复现。

本次已补齐上述功能并完成现网部署与实测。按细则口径，**10 个基础评分点均达到“优秀”档所要求的功能覆盖，可以按 100 分准备答辩**；仍有证书信任、邮件发信和主题标签 UI 三项现场风险，见第四节。

## 二、逐项核对

| 序号 | 评分点 | 本次核对 | 证据 |
| --- | --- | --- | --- |
| 1 | 身份认证与首页 | 优秀 | `@whu.edu.cn` 白名单注册；校外邮箱注册被拒并提示；未登录访问仓库/代码/下载 303 到登录；匿名首页与登录后工作台均新增“近期推荐/收藏量/发行版下载”排行；注册页可直接选择学生、分团委或分党委身份 |
| 2 | 代码发布 | 优秀 | 网页新建仓库，名称与简介均 `required`；网页逐文件上传与 HTTPS `git push`；仓库页显示目录并渲染 README。细则为“文件或压缩包”，文件上传已满足 |
| 3 | 代码更新与版本管理 | 优秀 | Gitea 原生：push/网页编辑、完整提交历史、任意提交 diff、分支创建切换、Tag/Release |
| 4 | 审核流程链条 | 优秀 | 新仓库：个人→分团委→分党委→智慧校园部→公开；分支更新：个人→分团委→分党委→原创者→智慧校园部→合入。进度条显示五环节，事件含处理人/时间/意见；驳回必填；记录按仓库长期保存。现网四段分支更新已实测 |
| 5 | 代码浏览与检索 | 优秀 | 行号与高亮；AI 工作台可读取当前仓库并解读代码；名称/简介关键词搜索、语言筛选 URL；`git clone` 与 ZIP 下载。主题标签检索依赖 Gitea 原生接口，未做独立 UI |
| 6 | 协作功能 | 优秀 | Gitea 原生 Issue、PR（创建/差异/合并）、Fork、Star 计数 |
| 7 | 角色与权限管理 | 优秀 | 注册时自助选择学生/分团委/分党委并确认一次，管理员可调整；普通用户、分团委、分党委、原创者、智慧校园部（站点管理员）分别校验；仓库协作者添加/移除与读写权限；越权推送/改设置被拒；管理员可禁用账号、下架/归档仓库 |
| 8 | 页面设计与交互 | 优秀 | 全站统一主题；首页→新建仓库 1 次、仓库代码页 ≤2 次、审核进度页 1 次；成功/失败/空/加载状态均有提示 |
| 9 | 性能、稳定性与安全 | 优秀 | 评审路径无崩溃/白屏；首页/仓库页实测远低于 5 秒；密码哈希、Token 加密、HTTPS 启用。自签证书仍会触发浏览器警告 |
| 10 | 部署交付与文档 | 优秀 | 线上地址可访问；部署、迁移、回退文档与用户说明齐全；本次把首页 React 源码、构建产物和公开快照脚本补回 `main`，按文档可复现 |

## 三、本次改动与实测

### 1. 多级审核与角色

- `services/review/review/models.py`：新增 `review_roles`、`review_request_stages`，记录分团委/分党委角色、申请类型、当前环节、原创者、分支与固定提交。
- `services/review/review/store.py`：申请开启、环节推进、驳回、重新提交、角色与待审核过滤。
- `services/review/review/app.py`：`kind=publish|branch_update`；分支列表；角色授予/撤销；按环节校验审核人；原创者选择；分支更新合并；发布可见性切换。
- `services/review/review/static/review.js`、`templates/review.html`、`static/review.css`：五环节进度条、角色管理、分支更新表单、按角色显示操作。

现网实测（临时账号，测试后清理）：

```
新仓库发布：submitted → league_approved → party_approved → campus_approved → published
          仓库 private=true → false，事件链 5 条，最终公开可读
分支更新：submitted → league_approved → party_approved → originator_approved
        → campus_approved → merged
        feature2.txt 已出现在 main，最终状态 approved
```

自动化检查：

- `python -m unittest discover -s services/review/tests -t services/review`：**33 项通过**。
- `node --test services/review/tests/test_review_ui.cjs`：**9 项通过**。
- 现网 Playwright 多账号流程：分团委、分党委、原创者、智慧校园部四个角色分别登录并通过；分支合并后 `feature2.txt` 从 `main` 可读取。

### 2. 首页推荐与排行

- `infra/platform/gitea-custom/frontend/src/pages/Landing.tsx`：新增“近期推荐项目”“收藏量排行”“发行版下载”区块；Star 榜按 `stars_count` 降序，下载量汇总 `releases[].assets[].download_count`。
- `infra/platform/gitea-custom/frontend/src/lib/api.ts`：改为读取公开快照 `/assets/app/landing.json`，匿名首页也能显示；登录后的 Gitea API 仍保留。
- `infra/platform/landing_data.py` + `luojia-landing-data.service/timer`：从本机 Gitea 数据库只读生成公开仓库快照，每 5 分钟刷新，不含私有仓库、用户邮箱或凭据。
- 现网验证：匿名首页出现“收藏与下载”与“近期推荐项目”，收藏榜 5 个仓库、下载榜 5 个仓库，均来自公开仓库。

### 3. 交付与源码完整性

- 补回 `infra/platform/gitea-custom/frontend/` 的 React/TypeScript 源码与构建配置；
- 重建并提交 `public/assets/app/*`；
- 同步现役 `home.tmpl`（React 岛 + 无 JS 回退），缓存版本升至 `v=8`；
- 新增公开快照脚本和 systemd 单元，避免“首页数据只能靠登录 API”的不可复现问题。

## 四、现场风险与说明

1. **HTTPS 证书**：现役为自签内部 CA，浏览器首次访问会提示“证书不受信任”，需点“继续访问”。这是信任链问题，不影响 HTTPS 加密；如评委要求绿锁，需要校内域名和受信 CA，当前未配置。
2. **邮件验证**：平台以 `@whu.edu.cn` 域名白名单作为校内身份判据，`REGISTER_EMAIL_CONFIRM=false`，不会发送验证邮件。细则注明“仅演示”，域名校验可现场演示；若要求真实收信，需要接入校内 SMTP。
3. **主题标签搜索**：Gitea 原生支持仓库主题，但现有探索页没有独立主题筛选控件；语言筛选通过仓库语言链接进入。若评委只按 UI 操作，建议现场用名称/简介/语言检索演示，主题标签作为原生接口能力说明。
4. **测试账号已清理**：本次现网多账号验证使用临时账号和演示仓库，验证后删除；不在交付环境中保留测试凭据。

## 五、复跑入口

```bash
# 审核服务单元测试
cd services/review
PYTHONPATH=<site>:$PWD/../integration:$PWD/../integration/c03:$PWD/../integration/chat:$PWD \
  python3 -m unittest discover -s tests -t .

# 审核页面 DOM 回归
NODE_PATH=/tmp/review-ui-test/node_modules node --test services/review/tests/test_review_ui.cjs

# 首页前端构建
cd infra/platform/gitea-custom/frontend
npm ci && npm run build

# 公开快照
python3 infra/platform/landing_data.py /path/to/gitea-custom/public/assets/app/landing.json
```

现网部署记录见 [发布审核部署说明](../../services/review/deploy/README.md) 与 [聊天工作台部署说明](../../services/integration/chat/deploy/README.md)。

## 六、附加分

附加分要求“在上述 10 个评分点之外，具有突出的创新功能或实用价值”。可现场展示：

- 多级审核角色与分支更新原创者审核，贴近校内真实发布治理；
- AI 工作台读取仓库、解释代码、生成修改建议与合并请求；
- 首页公开快照在“必须登录才能看仓库”的前提下，仍提供匿名推荐与排行；
- 审核角色管理、审核时间线、AI 静态审查建议。

附加分按评委口径另行评定，本文不自行计分。
