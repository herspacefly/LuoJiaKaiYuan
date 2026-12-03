# 项目服务器访问约定

2026-11-11，用户确认已购买项目服务器，并指定今后需要服务器时优先使用 Workbench CLI，非必要不使用 SSH。本文件记录连接入口和本地 CLI 用法，供后续成员与 AI 开工时查阅。

## 连接入口

| 项目 | 用户提供的信息 |
| --- | --- |
| ECS 实例 ID | `i-bp1cgu6q2xx1uelxxn18` |
| 默认连接命令 | `workbench connect -i i-bp1cgu6q2xx1uelxxn18` |
| 必要时的 SSH 备用入口 | `ssh LuoJiaKaiYuan`，用户已配置 SSH config |

后续先使用 Workbench；只有 Workbench 无法完成当前必要操作或存在已确认的连接故障等实际需要时，才使用 SSH，并说明原因。不要因为习惯或方便直接切换 SSH。SSH 别名是用户本机配置，不假设其他成员电脑也已配置。

服务器已购买是用户确认的信息。2026-11-11 建立本约定时未连接实例，这是历史记录；后续连通性与部署状态以实际任务证据为准，不把本机结果当作服务器验收。2026-11-28 已通过 Workbench 完成原生协作者菜单样式修复的备份、部署及服务检查，见[专项记录](../acceptance/evidence/collaborators-menu-fix/README.md)。

## Workbench CLI 常用操作

2026-11-11 在当前 WSL 环境核对：可执行文件为 `/usr/local/bin/workbench`，`workbench version` 输出 `v1.0.4`。下列参数来自本机 `--help`；换环境或版本后可先重新查看帮助，不自动升级、重新配置凭据或读取凭据文件。

```bash
workbench --help
workbench connect --help
workbench exec --help
workbench upload --help
workbench download --help
workbench version
```

需要交互操作时：

```bash
workbench connect -i i-bp1cgu6q2xx1uelxxn18
```

`connect` 会自动重连已有的 detached 会话，否则创建会话；`--new` 可显式新建。交互会话内 `/exit` 或 Ctrl+D 退出并关闭会话，`/detach` 保留会话以便稍后重连。连接后先核对身份和当前目录，再执行任务需要的操作。

自动化执行优先使用 `exec`，例如在需要服务器时只读核对身份：

```bash
workbench exec -i i-bp1cgu6q2xx1uelxxn18 -c 'id' --timeout 30
```

每次 `exec` 都是独立 shell，前一次的 `cd`、`export` 不会保留。远端命令用合适的 shell 引号，防止变量或命令替换先在本机展开；不要把真实凭据写入命令行或输出。`-o json` 可请求 JSON 输出。CLI 帮助中的默认用户名是 `root`，不代表已确认远端身份或获得额外操作权限；需要其他身份时使用经确认的 `--user-name`。region 默认由 CLI 推断，只有实际需要时才传入已确认的 `--region`。

需要传文件时，按以下模板替换路径后使用：

```bash
workbench upload ./local-file /remote/path -i i-bp1cgu6q2xx1uelxxn18
workbench download /remote/file ./local-path -i i-bp1cgu6q2xx1uelxxn18
```

帮助说明上传、下载经阿里云 OSS 中转；传输前核对文件、目的路径及任务范围。不要默认加 `--force` 覆盖已有文件。

## 使用范围与结果记录

本约定确定访问方式；服务器变更遵守[项目规则](../../AGENTS.md)及当前任务授权。用户于 2026-11-28 明确授权：在已确定的项目目标和功能范围内，AI 可自主修改必要服务器文件与配置、备份、部署已完成的功能，并按需重启相关服务。修改前保存必要备份和可执行恢复方案，部署后主动验证功能与服务状态，异常时及时回滚，不对常规步骤反复索取确认。

该授权不包括随意删除真实用户数据/仓库、改变既有用户权限或协作者关系，也不自动允许开放不必要端口或外发私有代码。额外付费、不可逆迁移、重大安全配置变化及可能造成较大影响的操作仍须先说明并确认；当前任务若有更具体限制，以用户最新明确要求为准。

发生连接或执行失败时，保留真实错误和退出状态，先用相应子命令的 `--help` 排查；不要把失败改记成功，不在输出中暴露凭据。实际连接、部署或验收时另记录命令、目标、环境与结果，本文件的帮助核对不能替代运行验收。
