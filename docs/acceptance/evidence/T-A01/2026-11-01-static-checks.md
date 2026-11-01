# T-A01 入口与目录静态检查

- 日期/时区：2026-11-01，Asia/Shanghai。
- 操作者：协助 A 张宇翔的作者 AI；独立评审者待指定，未签署。
- 任务/验收：T-A01 / AC-DOC 中入口、目录、链接和文本规则部分。不是 T-A05 的完整文档验收。
- 环境/权限：当前项目本地副本，已有 Python 3、Git 和 jsonschema；不安装依赖、不执行外部仓库代码、不启动服务。
- 隔离：本副本 `.local/worktrees/T-A01-herspacefly`；只传入 T-A01 的 8 个文件，排除同目录并发 T-A02 的交接与后续修改。
- 输入：基线 `63ea2c66621cae0f131e14a1b09225a162797bb7` 加本任务工作区文档；被检查提交见 [handoff.json](../../../planning/ai-handoffs/T-A01/handoff.json)。无应用运行时、镜像或接口冻结版本。
- 事实：37 项任务、115 项功能矩阵；服务及工具目录均只有职责 README，无应用、Compose 或依赖锁文件。

## 复跑命令

在仓库根目录复制执行以下命令。命令只读项目文件及 Git 规则，反例仅复制内存中的交接数据；不创建真实凭据或测试仓库。jsonschema 为本机已有检查工具；其他成员若缺少该工具，应如实记 Schema 检查 NOT_RUN，不在 W1 自动安装运行依赖。

```bash
python3 - <<'PY'
import copy
import json
import re
import subprocess
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit
from jsonschema import Draft202012Validator

root = Path.cwd().resolve()
def git(*args, input=None):
    return subprocess.run(['git', *args], input=input, text=True,
                          capture_output=True, check=True).stdout

paths = sorted(set(git('ls-files', '-z').split('\0')) |
               set(git('ls-files', '--others', '--exclude-standard', '-z').split('\0')))
files = [root / p for p in paths if p]
texts = {}
for path in files:
    data = path.read_bytes()
    text = data.decode('utf-8')
    assert not data.startswith(b'\xef\xbb\xbf'), path
    assert b'\r' not in data and data.endswith(b'\n'), path
    assert '\ufffd' not in text, path
    texts[path] = text
print(f'PASS UTF-8/no-BOM/LF/final-newline: {len(files)} files')

def prose(text):
    return re.sub(r'^```[^\n]*\n.*?^```[^\n]*$', '', text, flags=re.M | re.S)

def anchors(text):
    result, counts = set(), {}
    for line in prose(text).splitlines():
        heading = re.match(r'^#{1,6}\s+(.+?)(?:\s+#+)?$', line)
        if not heading:
            continue
        title = heading[1].lower().replace('`', '')
        slug = ''.join(c for c in title if c in ' -_' or
                       unicodedata.category(c)[0] in 'LN').replace(' ', '-')
        number = counts.get(slug, 0)
        counts[slug] = number + 1
        result.add(slug if number == 0 else f'{slug}-{number}')
    return result

def target(source, href):
    url = urlsplit(href)
    assert not url.scheme and not url.netloc
    path = (source.parent / unquote(url.path)).resolve() if url.path else source
    assert path.is_relative_to(root), f'outside repository: {source}: {href}'
    assert path.exists(), f'missing: {source}: {href}'
    if url.fragment:
        assert path.suffix == '.md' and unquote(url.fragment) in anchors(path.read_text()), (source, href)

links = 0
for path, text in texts.items():
    if path.suffix != '.md':
        continue
    for href in re.findall(r'\[[^\]\n]*\]\(([^\s)]+)\)', prose(text)):
        if urlsplit(href).scheme or href.startswith('//'):
            continue
        target(path, href)
        links += 1
print(f'PASS relative file/directory links and heading anchors: {links}')
for href in ['missing-T-A01.md', '#missing-t-a01', '../outside-T-A01.md']:
    try:
        target(root / 'README.md', href)
    except AssertionError:
        continue
    raise AssertionError(f'negative link accepted: {href}')
print('PASS synthetic link rejection: missing file, missing anchor, outside repository')

for folder in ['apps', 'infra', 'scripts', 'tests', 'services/integration', 'services/ai', 'services/scanner']:
    entries = sorted(p.relative_to(root / folder).as_posix() for p in (root / folder).rglob('*') if p.is_file())
    assert entries == ['README.md'], (folder, entries)
for name in ['.editorconfig', '.gitattributes', '.gitignore', 'AGENTS.md']:
    assert root / name in texts
assert 'charset = utf-8' in texts[root / '.editorconfig']
assert 'end_of_line = lf' in texts[root / '.editorconfig']
assert '*.md text eol=lf' in texts[root / '.gitattributes']
print('PASS current directory boundaries and text configuration')

ignored = ['.env', '.env.local', '.local/probe', 'secrets/probe', 'probe.key', 'probe.pem',
           'data/probe', 'backups/probe', 'logs/probe', 'node_modules/probe', '.venv/probe']
visible = ['.env.example', '.env.test.example', 'docs/acceptance/evidence/T-A01/probe.md',
           'docs/planning/ai-handoffs/T-A01/handoff.json']
probe = subprocess.run(['git', 'check-ignore', '--no-index', '--stdin'],
                       input='\n'.join(ignored + visible) + '\n', text=True, capture_output=True)
assert probe.returncode == 0 and set(probe.stdout.splitlines()) == set(ignored), probe.stderr
print(f'PASS ignore rules: {len(ignored)} ignored, {len(visible)} visible (no files created)')

matrix = []
for line in texts[root / 'docs/research/github-feature-matrix.md'].splitlines():
    if re.match(r'^\| [A-Z]+-\d+ \|', line):
        cells = [c.strip() for c in line.strip('|').split('|')]
        assert len(cells) == 9 and all(cells), line
        matrix.append(cells)
assert len(matrix) == 115 and len({c[0] for c in matrix}) == 115
sources = texts[root / 'docs/research/sources.md'] + texts[root / 'docs/research/security-sources.md']
for cells in matrix:
    for source in re.findall(r'(?:GH|GT|S)\d+', cells[8]):
        assert re.search(r'\b' + source + r'\b', sources), source
tasks = {}
for line in texts[root / 'docs/planning/backlog.md'].splitlines():
    match = re.match(r'^\| \[[ x]\] (T-[ABCD]\d{2})\b', line)
    if match:
        cells = [c.strip() for c in line.strip('|').split('|')]
        assert len(cells) == 6 and all(cells) and match[1] not in tasks, line
        tasks[match[1]] = set(re.findall(r'T-[ABCD]\d{2}', cells[2]))
assert len(tasks) == 37
done = set()
def visit(task, active):
    assert task in tasks and task not in active, (task, active)
    if task not in done:
        for dependency in tasks[task]:
            visit(dependency, active | {task})
        done.add(task)
for task in tasks:
    visit(task, set())
for name in ['ISSUE_TEMPLATE/bug_report.md', 'ISSUE_TEMPLATE/feature_request.md',
             'ISSUE_TEMPLATE/task.md', 'PULL_REQUEST_TEMPLATE.md']:
    assert texts[root / '.github' / name] == texts[root / '.gitea' / name], name
print('PASS 115 matrix rows/9 fields/source IDs; 37 tasks/6 fields/acyclic dependencies; 4 template pairs')

schema = json.loads(texts[root / 'docs/planning/ai-prompts/handoff.schema.json'])
record = json.loads(texts[root / 'docs/planning/ai-handoffs/T-A01/handoff.json'])
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
validator.validate(record)
for artifact in record['artifacts']:
    path = (root / artifact['path']).resolve()
    assert path.is_relative_to(root) and path.is_file(), path
for check in record['checks']:
    if check['evidence_path']:
        assert (root / check['evidence_path']).is_file(), check
bad = copy.deepcopy(record)
del bad['readiness']
bad_done = copy.deepcopy(record)
bad_done['status'] = 'done'
bad_done['readiness']['acceptance_ready'] = False
bad_repo = copy.deepcopy(record)
bad_repo['pr_url'] = 'https://github.com/example/other/pull/1'
assert all(not validator.is_valid(case) for case in [bad, bad_done, bad_repo])
print('PASS handoff Schema/artifact/evidence paths; rejected missing readiness, premature Done, foreign PR')
PY
```

以上矩阵/依赖/模板检查仅为配套静态回归，不表示执行 T-A02/T-A04/T-A05 或核验上游资料的当前有效性。链接检查覆盖当前 Markdown 中代码围栏外的显式相对链接与标题锚点，不请求外链，也不验证服务 URL；代码块中的未来路径不当作已存在文件。目录断言是本次 W1 快照，未来合法实现到来后需按新阶段更新，不据此回退源码。

另运行：`git diff --check`；提交前运行 `git diff --cached --check`，由作者 AI 审阅全部暂存差异和敏感信息；用 `git apply --check docs/acceptance/evidence/T-A01/backlog-member-facts.patch` 验证范围外补丁能应用，但不实际应用。

## 操作与结果

| 命令/操作 | 预期 | 本次实际 | 退出码/结果 |
| --- | --- | --- | --- |
| 上述 Python 完整代码块 | 相对导航、格式、目录、忽略规则和交接结构符合本阶段 | 57 个文件；951 个相对链接/锚点；7 个仅 README 的职责目录；11 个应忽略、4 个应保留路径均符合预期 | 0 / PASS |
| 同一命令的配套回归 | 矩阵/任务/模板完整 | 115 行矩阵九字段及来源存在；37 项任务六字段且依赖无环；4 对模板一致 | 0 / PASS |
| 同一命令的合成反例 | 无效或越界输入不得通过 | 拒绝不存在文件、不存在锚点、仓库外路径；Schema 拒绝缺 readiness、提前 Done、其他仓库 PR | 0 / PASS（预期拒绝） |
| `git diff --check` | 无空白差异错误 | 无输出 | 0 / PASS |
| `git apply --check docs/acceptance/evidence/T-A01/backlog-member-facts.patch` | 补丁可应用，原文件不变 | 无输出，未执行 apply | 0 / PASS |

原目录初查曾包含并发 T-A02 的记录（58 个文件），隔离后重新检查本任务交付树为 57 个文件，其他结果一致。

暂存首检 `git diff --cached --check` 退出 2：新补丁的三行空白上下文自带空格。将空白上下文行规范化为空行，保持差异内容不变；先用标准 `git apply --check -` 验证规范化候选可应用，随后复验补丁与暂存检查。没有更改检查阈值或忽略错误。

Schema 结构通过不证明文档内容、真实资源或评审已经就绪。现有规则足够，本任务未修改 `.editorconfig`、`.gitattributes`、`.gitignore` 或 AGENTS.md。最终 `git diff --cached --check` 已退出 0。全部 8 个暂存文件经范围核对和作者 AI 逐项差异审阅，已知凭据格式扫描无命中（此扫描不代表完整 secret 检测）。

源文档提交 `4c69004cdcca4c5b28db7c1225487d06089babc7` 已正常快进推送到 `herspacefly/LuoJiaKaiYuan` 的 `ZhiXieYunShu(Zhang)`，push 退出 0，远端从 `63ea2c6` 前进到 `4c69004`。纯文档路径未创建 PR。随后仅补记本证据和交接元数据，最终记录提交见 PROGRESS 和 Git 历史；不把推送当作独立评审或验收。

## 限制与下一步

- 真实 Gitea/API、模型、扫描器、CI、隔离、部署和恢复：NOT_RUN；本任务没有这些运行目标，也未获准在 W1 执行。
- B/C/D 人工上手、模板远程 UI、独立评审：NOT_RUN。T-A01 文档交付已按下述负责人确认标 Done；完整 AC-DOC 和其他 W1 任务仍单独核验。
- 范围外发现与可应用修复：[backlog 姓名/账号补丁](backlog-member-facts.patch)。用户本次未授权修改任务表，补丁尚未应用，见 [BLOCKED](../../../planning/ai-handoffs/T-A01/BLOCKED.md)。
- 无真实凭据、模型外发或真实数据变更；忽略/失败反例均为内存数据或不存在的合成路径，无需清理。根文本规则保持原值。

## 负责人确认

- 日期：2026-11-01（Asia/Shanghai）。
- 确认人：张宇翔（herspacefly，当前用户），作者 AI 据本会话原文登记。
- 原文：“已确认没有问题，文档性的修改可以直接标为Done。A01是否已完工？下一步是否是进行A04？”
- 对象：已交付的 T-A01 源文档 `4c69004cdcca4c5b28db7c1225487d06089babc7` 及交接 `1968785f7894fbacf2444cbc5836c9e3c5836cf9`。
- 判定：负责人明确确认本次文档交付，T-A01 标 Done，验收阻塞解除。此为真实用户确认，不是作者 AI 自行批准，也不伪装为 B/C/D 独立评审。
- 本轮仅更新完成状态及记录；已复跑同一静态命令，57 个文件、954 个相对链接/锚点、交接 Schema 与其反例检查通过（退出 0），`git diff --check` 和补丁可应用检查通过。任务解析器支持完成复选框，提前 Done 反例明确将 acceptance_ready 设为 false，继续验证拒绝行为。
- 真实服务、人工上手和完整阶段验收的 NOT_RUN 保持；其他任务、核心选型及安全门禁不由本次确认自动通过。
