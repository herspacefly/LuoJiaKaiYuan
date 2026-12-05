# 演示数据与演示路线（2026-12-05）

本文只描述演示环境和操作顺序，**不包含任何密码**。演示账号密码保存在服务器 `/opt/luojia/demo/demo-accounts.txt`（`root` 600），请勿提交到仓库或发到公开群。

## 一、演示账号

| 账号 | 角色 | 用途 |
| --- | --- | --- |
| `demo-student` | 学生（普通用户） | 主演示账号：仓库所有者、PR 作者、发布申请人 |
| `demo-student2` | 学生（协作者） | 协作演示：PR、Issue、Fork、分支更新申请人 |
| `demo-league` | 分团委审核员 | 审核链第一环 |
| `demo-party` | 分党委审核员 | 审核链第二环 |
| `demo-campus` | 智慧校园部（站点管理员） | 最终发布、分支合入、后台管理 |
| `admin` | 原站点管理员 | 运维保留 |
| `spacefly` | 原站点账号 | 运维保留 |

组织 `whu-cs`（武汉大学计算机学院开源组）包含 `core-dev`（写权限）与 `reviewers`（只读）两个团队。

## 二、数据清单

| 仓库 | 可见性 | 用途 |
| --- | --- | --- |
| `demo-student/luojia-demo-c` | 公开 | 主演示：C 实验、8 次提交、2 分支、Tag/Release（47 次下载）、4 星、1 Fork、Issue/PR/Wiki/协作者、Word/Excel 文档 |
| `demo-student/data-viz-course` | 公开 | 2 星、2 个 Release（12 次下载）、Issue、待审 PR |
| `whu-cs/ml-lab` | 公开 | 组织仓库、2 星、2 个 Issue、Release（5 次下载）、Wiki |
| `demo-student2/luojia-demo-c` | 公开 | Fork 演示 |
| `demo-student/paper-2026` | 私有 | 发布审核：待分团委 |
| `demo-student2/space-sim` | 私有 | 发布审核：待分党委 |
| `demo-student/rejected-demo` | 私有 | 已驳回，演示修改后重提 |

审核链数据：3 条已通过并公开（含完整五段事件），1 条待分团委，1 条待分党委，1 条已驳回，1 条分支更新待原创者。
获奖数据：`whu-cs` 赛事 1 届、2 个作品（1 个已核验一等奖、1 个待核验二等奖）。

## 三、演示路线（对应评分细则）

1. **身份认证与首页**：未登录访问 `/demo-student/luojia-demo-c` 会跳登录；用校外邮箱注册被拒；首页展示推荐、收藏榜、下载榜和统计。
2. **代码发布**：`demo-student` 新建仓库（名称+简介必填），网页上传文件或命令行推送；仓库页显示目录与 README。
3. **代码更新与版本**：查看提交历史、任意两次 diff、分支；发布后的 `main` 已加保护，可现场演示直推被拒，改走分支 + PR。
4. **审核流程**：`paper-2026` 提交发布 → `demo-league` → `demo-party` → `demo-campus` 发布；进度条、驳回意见、按仓库查询记录。分支更新用 `feature/api`（待原创者）继续。
5. **代码浏览与检索**：文件行号、AI 工作台解读；探索页按语言/主题标签筛选（主题：`c`、`python`、`machine-learning` 等）。
6. **协作**：Issue 创建/评论/关闭、PR 差异/评审/合并、Fork、Star 计数。
7. **角色与权限**：三类角色分权；`demo-student2` 为协作者；越权推送被拒；管理员禁用账号、下架仓库。
8. **页面与交互**：全站主题、三级页面、成功/失败/空/加载提示。
9. **性能与安全**：HTTPS、密码哈希、Token 加密；首页与仓库页加载时间。
10. **部署交付**：`scripts/release/` 的发布校验与回滚手册。

## 四、演示前检查

```bash
systemctl is-active luojia-review.service luojia-chat.service
curl -k -s -o /dev/null -w '%{http_code}\n' https://121.199.46.119:18443/
curl -k -s -o /dev/null -w '%{http_code}\n' https://121.199.46.119:18443/awards/board.json
```

浏览器首次访问自签证书站点需点“继续访问”。不要把 `/opt/luojia/demo/demo-accounts.txt` 截图或上传。