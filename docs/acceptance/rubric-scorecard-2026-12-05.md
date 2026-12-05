# “珞珈开源”评分细则复核与补齐（2026-12-05）

对象：`https://121.199.46.119:18443/` 与 `main`（含 PR #95）。本文只记录本轮实际改动、实际运行结果和仍未完成项；现场演示准备（证书、邮件中继、演示账号、演示数据）不在本轮范围。

## 一、本轮补齐的缺口

| 细则项 | 原缺口 | 本轮实现 | 状态 |
| --- | --- | --- | --- |
| 4 审核流程链条 | `protected_branch` 为 0，有写权限者可直推默认分支绕过审核；先改可见性后落库，失败会“已公开但无记录” | 发布通过时使用审核人 token 为默认分支建立保护：禁止直推、仅站点管理员可合并 PR；先写 `review_effects` 意图再改 Gitea，成功后才记 `published/merged`；失败返回可重试错误，管理员可重试；新增已发布仓库补保护接口 | 已上线 |
| 5 代码浏览与检索 | 探索页没有主题标签控件，匿名也不能用 Gitea API 取标签 | 探索页新增语言下拉与主题标签输入（`?q=<topic>&topic=1&language=<lang>`）；公开快照新增 `topics/languages` 聚合，匿名可读且不含私有仓库 | 已上线 |
| 2 代码发布 | 简介必填只在 JS，发布空简介仓库仍可进入公开列表 | 发布申请时服务端校验简介非空，为空返回 `DESCRIPTION_REQUIRED` | 已上线 |
| 8 页面设计与交互 | 首页推荐区无加载/失败/空数据提示；贡献记录 0 条时是空白日历；审核提交成功无文案 | 首页骨架屏与失败/空提示；贡献 0 条（且无 `?date=` 深链）显示说明；审核提交显示“已进入分团委审核” | 已上线 |
| 10 部署交付与文档 | v1.0.0 发布单元 failed（用宿主 Python 3.6 编译 3.12 代码误报）；无统一校验入口 | 新增 `scripts/release/verify_release.py`（按清单校验字节、用服务解释器编译、探测健康端点）与回滚手册；README 给出六步装配顺序 | 已上线 |

## 二、实际运行结果

- `services/review`：**50 项通过**（新增分支保护顺序、效果失败可重试、重复保护、简介必填、重试需管理员）。
- `scripts/release`：**6 项通过**。
- `infra/platform`：`test_landing_data` + `test_gitea_custom` **16 项通过**（1 项需隔离 PostgreSQL 跳过）。
- 前端：`npm run build` 通过；`test_contributions_ui.cjs` 4 项、`test_review_ui.cjs` 13 项、`test_repository_ui.cjs` 5 项通过。
- GitHub Actions：`regressions`、`sync-tests` 均通过（PR #95）。

## 三、现网部署记录

- 备份：`/opt/luojia/backups/20261205-rubric-100/files-before.tar.gz`。
- 安装 14 个文件后用服务解释器校验：`rubric-100 verified: 14 files`。
- `systemctl restart luojia-review.service`：active；`review_effects` 表由 `init-db` 增量创建（10 列）。
- `docker restart luojia-b02-a8a11e8d-gitea-1`：healthy；首页、登录页、静态资源均 200。
- 首页快照已刷新，新增 `topics`、`languages` 字段。
- `luojia-deploy-v1-0-0-6370c51.service` 的失败状态已 `reset-failed`；当前无 failed 单元。
- 匿名探针：`/` 200（0.07s）、`/user/login` 200、`/api/healthz` 200、`/assets/app/luojia.js` 200。

## 四、仍未完成 / 需要人工处理

1. **主题标签数据为空**：Gitea 的 `topic` 表当前为 0 条，筛选控件可用但下拉没有候选项。请给 2–3 个演示仓库在仓库设置里添加主题标签（例如 `c`、`machine-learning`），5 分钟后快照自动刷新。
2. **存量仓库的分支保护**：保护规则在“下一次发布通过”时自动建立；已公开的 10 个仓库需要管理员在审核页点击“为已发布仓库补建分支保护”一次（使用管理员自己的 token，不需要额外凭据）。
3. **AI 代码关键词检索**：已实现受控检索工具（递归 Git 树 + raw 读取，最多 24 个文件、96 KiB/文件、20 处匹配，跳过敏感路径与含凭据文件），关键词必须来自用户本轮消息。它不是全库索引：超出 400 条树的仓库只检索前 400 个 blob，结果会标注 `truncated`。
4. **现场演示条件**（本轮范围外）：自签证书、无真实邮件验证、演示账号与演示数据。

## 五、复跑入口

```bash
cd services/review && PYTHONPATH=../integration:../integration/c03:../integration/chat:$PWD \
  python3 -m unittest discover -s tests -t .
cd scripts/release && python3 -m unittest test_verify_release
cd infra/platform && python3 -m unittest test_landing_data test_gitea_custom
cd infra/platform/gitea-custom/frontend && npm run build
```