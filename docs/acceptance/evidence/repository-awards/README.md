# 仓库获奖与赛事看板验收

2026-11-29（北京时间），获奖功能已接到现有珞珈开源站点。可从主导航的「获奖看板」进入，或直接访问[真实看板](https://121.199.46.119:18443/awards/)与[只读演示](https://121.199.46.119:18443/awards/?demo=1)。演示数据来自内置样例，真实赛事目录和审核队列初始为空。

## 验证结果

| 层次 | 命令与结果 |
| --- | --- |
| Gitea 协议替身与独立 SQLite | `python -m unittest discover -s services/awards/tests -v`，3 项通过。覆盖自报无待办、逐项核验、同仓库合并、筛选后排序、证明权限、共享领取与人员撤权、举报合并、下架及公开范围变更 |
| 构建 | `npm --prefix services/awards run build` 成功，自托管 Three.js 产物及许可随发布包部署。 `npm --prefix services/awards audit` 报告 0 项已知漏洞 |
| 线上浏览器 | `node services/awards/tests/browser.cjs https://121.199.46.119:18443`，对经过平台 CA 验证的站点证书使用公钥匹配。实际经过首页导航，查看作品、拖动旋转、切换背景赛事、筛选已核验、切换 2D 并刷新保持选择。375px 视口模拟 WebGL 不可用，自动转到 2D 且无横向溢出 |
| 线上身份和仓库 | Workbench 在服务器执行 `live_oauth.py`。临时普通账号创建私有仓库，通过真实 Gitea OAuth 完成登录并访问自己的仓库管理页。匿名访问和普通账号访问赛事管理被拒。检查原生仓库入口上下文、可见性弹窗和获奖退出。测试账号及其仓库在同次验证后删除 |
| 服务检查 | `caddy validate` 通过。站点 CA 验证后的首页、Gitea 健康、获奖健康、演示和 3D 构建产物 检查通过。最终 Caddy、Gitea、PostgreSQL 均 healthy |

本次未使用真实赛事或正式账号执行线上申报、核验或举报。管理员按实际单位授权和录入赛事奖项后，即可由仓库所有者走业务流程。当前用户实际的单位与资格由管理员选择。

## 部署与恢复

通过 Workbench 部署至隔离的 `luojia-awards` 容器，业务库存放于 `/opt/luojia/awards/state`。运行版本位于 `/opt/luojia/awards/releases/20261129-2`，应用发布包 SHA-256 为 `90fecaea73a1780ae69a78d27c2809c4eff78afc455986e7cb135b77ad05e113`。首轮接线备份在 `/opt/luojia/awards/backups/awards-fngv6vlf`，含原 Caddy 配置、Gitea footer 及原件摘要。接线重启 Caddy 和 Gitea，最终应用更新只重启获奖容器，独立 SQLite 库继续使用。上一版获奖容器处于停止状态，供必要的应用版本回滚。

部署、使用与恢复方法见[获奖服务说明](../../../../services/awards/README.md)。
