# GitHub 私库镜像导入核心模块

Python 3.11+、Linux/WSL（POSIX）和系统 Git；仅标准库，无 pip 运行依赖。独立模块不修改上游 Gitea，也不自行启动 HTTP 接口。本模块可供后端调用，不自带新网页接口。2026-11-28 已随仓库服务部署到现役，并完成真实 GitHub 公开源调用验收；网页迁移仍使用 Gitea 原生表单，见[部署记录](../../docs/acceptance/evidence/upstream-sync/live-deployment-2026-11-28/README.md)。真实私库 PAT 验收未运行。凭据通道参考本仓库 C07 的 ASKPASS 模式，但不继承其历史验收。

## 安装与调用

Ubuntu/WSL 安装依赖：

```sh
sudo apt-get update
sudo apt-get install -y git python3
# 确认 Python >= 3.11；无需 pip install GitPython。
python3 --version
git --version
```

从仓库根目录运行，或将仓库根加入 PYTHONPATH；复制模块时须同时保留 askpass.py 的可执行权限（chmod 755）。

```python
import os
from services.repository_import import import_repository

# 这些凭据来自后端秘密存储/任务输入，不写源码、不从浏览器传入平台管理 Token。
result = import_repository(
    source_url="https://github.com/OWNER/PRIVATE_REPO.git",
    github_pat=os.environ["IMPORT_GITHUB_PAT"],
    target_path="platform-user/new-repository",
    platform_url="https://gitea.internal.example",  # 后端固定配置
    target_username="platform-user",
    target_token=os.environ["IMPORT_TARGET_TOKEN"],  # 仅该目标的普通写入权限
    timeout=300,                                    # 每条 Git 命令最多 5 分钟
    work_root="/var/lib/luojia-import/jobs",          # 隔离 worker 专用、预先创建的目录
    # ca_file="/run/config/combined-ca-bundle.pem",  # 可选，须包含公共根和平台内部 CA
)
# result 不含原始凭据；不要记录函数参数、HTTP 请求体或环境变量。
print(result)
```

输入是 HTTPS GitHub URL、PAT 和平台相对仓库路径 owner/repository。目标地址由后端固定 base 拼接；不接收客户端任意内部 URL/本地文件路径。URL 内嵌凭据、查询参数、路径穿越、其他源域名、非 HTTPS 均拒绝。

GitHub PAT 通过 GIT_ASKPASS 返回给 Git，仅出现在该子进程的环境/凭据输入，不在 argv、URL、Git 远程配置、脚本文件或返回值中。源和目标分别使用独立环境，平台写入命令不携带 GitHub PAT。子进程环境仍属于敏感数据，worker 必须使用专用 UID、隔离 PID/存储，禁止调试器、环境转储和请求体日志。

## 调用前置条件

1. 用平台原生创建接口创建空目标库，并检查当前调用者对其有导入/写入权限。用户私库默认应创建私有目标。模块不使用管理员 Token，不直接操作 Gitea 底层裸仓库目录或数据库。
2. 空库预检只是快速检查。真正推送使用全部源引用的显式 refspec、逐引用“原先不存在”的 force-with-lease 和 atomic，由目标 Git 服务端检查；禁用 clone 带来的 remote.origin.mirror 配置，不使用会删除并发引用的 push --mirror。并发创建同名不同 OID 引用会拒绝原子推送；新增其他引用不会被删除，最终对照不一致返回失败。调用方仍应串行化同一目标的导入以改善体验，但数据保护不依赖进程内锁或文档约定。不对现有库执行覆盖导入。
3. 在隔离 worker 中运行，使用专用工作盘、磁盘/CPU/内存/PID 配额，不挂载 Docker socket 或平台数据目录。不执行源库安装脚本、工作流、子模块更新或 hooks。Git 二进制及 Python 需由维护者更新。
4. GitHub 读取令牌至少授予指定源库 Contents: Read-only，Metadata 默认读取；目标使用仅有该库写入能力的普通凭据。若平台 PAT 作用域较宽，调用方还须验证用户与目标的授权关系。
5. 使用 HTTPS 和受信任 CA。ca_file 是后端配置，不是请求参数。默认不继承宿主机 Git 配置、代理、trace 或凭据助手；需要出站代理时在隔离 worker 的受控网络层提供，不能依赖用户 shell 的代理环境变量。

同步调用会阻塞，HTTP 层应认证后入队返回 job_id，而非在主事件循环中等待。整个任务可包含多条 300 秒命令；任务队列另外设置总时限、取消机制和资源预算。不要将 PAT 发送到任务日志、未加密数据库或错误跟踪系统。

## 流程及返回

先检查目标空库，再 clone --mirror（无 Token URL），fsck --full --strict，remote set-url origin，然后原子创建全部源引用，最后比较全部 refs 的 OID。对确实为空的目标，结果与 mirror 相同；显式 create-only 推送避免 mirror 对并发引用的强制覆盖/删除。临时 HOME、镜像和配置位于随机 0700 TemporaryDirectory，成功、普通异常、命令超时均清理。超时/输出超限会杀死整个进程组并等待退出。单条 stdout+stderr 合计上限 256 KiB，避免错误日志无限占用内存。

```json
{"ok": true, "code": "OK", "stage": "done", "message": "代码及全部 Git 引用导入并校验成功。", "error_log": "", "target_may_have_changed": true}
```

| code | 意义 |
| --- | --- |
| INVALID_INPUT / GIT_NOT_INSTALLED | 输入不符合约束 / 缺少 Git |
| AUTH_FAILED | 401 或明确认证失败 |
| PERMISSION_DENIED | 403、读写权限不足 |
| NOT_FOUND_OR_NO_ACCESS | 404、源不存在或令牌无权读取，不能仅凭 404 区分 |
| TARGET_NOT_EMPTY | 目标已有引用，未克隆/推送 |
| TARGET_CHANGED | 推送时源引用对应的目标已有不同内容，拒绝覆盖 |
| TIMEOUT / NETWORK_ERROR | 命令超时 / DNS、连接或 TLS 错误 |
| OUTPUT_LIMIT | 命令输出超过内存上限 |
| PUSH_REJECTED | 保护分支、隐藏引用、原子推送不支持等目标拒绝 |
| VERIFY_FAILED | 推送后 refs 不一致 |
| GIT_ERROR / INTERNAL_ERROR | 其他 Git / 服务内部失败 |
| CLEANUP_FAILED | 本地临时目录删除失败，不能报告成功 |

error_log 是长度受限且脱敏的 Git stderr；替换原始/URL 编码 PAT、Basic 凭据和 URL 用户信息为 ***。不返回异常 repr 或堆栈。stage 区分源认证与目标认证。target_may_have_changed 表示已开始推送；即使客户端超时也不能断言目标未改变，不自动删除远程库或盲目重试。

## 准确边界

- 镜像会包含 refs/pull 等源平台专用引用；Gitea 若拒绝隐藏引用，原子推送失败，返回 PUSH_REJECTED，不降级、忽略错误或伪称完整导入。只有业务明确只要分支/标签时，才能另定义过滤策略。
- 本模块迁移 Git 对象和引用，不迁移 LFS 实体、Issues、PR、附件、Wiki 或平台账号。调用方还需核对/设置目标平台的默认分支、运行真实接线验收。
- fsck 是 Git 完整性检查，不是 secret/SAST/SCA 扫描。此模块不是可信发布或安全放行门禁；正式导入应在暂存目标完成平台要求的扫描和首写保护。
- finally 无法在 SIGKILL、断电或内核故障时保证删除；worker 应配合任务清单和专用工作目录的过期清理。CLEANUP_FAILED 须告警处理。不声称已经验证文件系统“安全擦除”或内存零化。

## 测试

```sh
python3 -m unittest discover -s services/repository_import/tests -v
```

测试涵盖输入约束、401/403/404/网络分类、脱敏、目标非空拒绝、超时/进程组清理、输出限制、凭据通道、正常/失败路径临时目录清理，以及真实 Git 对象和分支/标签的镜像往返。真实 Git 单元测试以本地裸库验证并发分支/标签/notes 不被删除及同名分支不被覆盖，并覆盖 URL/哈希中状态码数字的误判回归。

另有实际 HTTPS 协议及真实 Gitea 集成测试：

```sh
# Docker/openssl/Git 可用，已缓存或允许拉取 images.lock.json 指定的 Gitea 镜像。
# 控制进程需 UID1000，或以 root 准备 UID1000 的受限 Gitea 容器：
sudo python3 -m services.repository_import.tests.verify_https_gitea
```

该测试使用本地受验证 TLS 的私有 GitHub 协议夹具、随机读写凭据及一次性真实 Gitea 容器，验证 Git 自身调用 ASKPASS、凭据不串用、目标私有/非空、分支标签、401/403/404、CA 验证及平台专有引用的完整导入或原子拒绝。Gitea 元数据由 post-receive 异步更新，验收轮询非空状态，不将刚完成推送时的短暂空标志当作最终结果。失败会返回非零并清理本轮容器。该夹具不是 github.com 的真实私库，不证明 GitHub PAT 实际授权、SSO 或出口网络已验收；真实私库验收仍需专用来源及限定读取 PAT。

GitHub Actions 工作流在隔离的 hosted VM 上运行同样检查，只给 contents:read，不注入平台或 GitHub 私库凭据。工作流不修改分支保护，也不代替已批准评审。原始隔离检查不代替生产验收；现役范围另见上述部署记录。

官方依据：[Git 凭据输入](https://git-scm.com/docs/gitcredentials)、[Git mirror/atomic 推送](https://git-scm.com/docs/git-push)、[GitHub 私有资源的 404 语义](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api#404-not-found-for-an-existing-resource)。
