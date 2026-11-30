"""Observe Gitea checks and inspect bounded patches without running repository code."""
import codecs
import re

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from .gitea import MAX_DIFF, SHA, _SECRET_CONTENT, repo_path, repository_content_path, valid_ref
from .webtools import _text

MAX_CHECKS = 16
STATES = ('pending', 'success', 'error', 'failure', 'warning', 'skipped')
MAX_FINDINGS = 24
HUNK = re.compile(rb'@@ -[0-9]{1,10}(?:,([0-9]{1,10}))? \+([0-9]{1,10})(?:,([0-9]{1,10}))? @@(?: .*)?')
CONFLICT_MARKER = re.compile(rb'(?:<<<<<<<|=======|>>>>>>>|\|\|\|\|\|\|\|)(?:[ \t]|$)')
SPACE_BEFORE_TAB = re.compile(rb'^[ \t]* \t')
FILE_METADATA = (b'index ', b'old mode ', b'new mode ', b'new file mode ', b'deleted file mode ',
                 b'similarity index ', b'dissimilarity index ', b'rename from ', b'rename to ',
                 b'copy from ', b'copy to ', b'--- ')


def _resolve(client, repo, ref):
    commit = client.resolve(repo, ref)
    if not isinstance(commit, str) or not SHA.fullmatch(commit) or (SHA.fullmatch(ref) and commit != ref):
        raise GiteaError('INVALID_COMMIT')
    return commit


def repository_check_status(client, repo, ref='HEAD'):
    if not valid_ref(ref):
        raise BoundaryError('INVALID_REF', 400)
    repo = client.repo_by_id(repo['id'])
    commit = _resolve(client, repo, ref)
    value, headers = client.request('GET', f'{repo_path(repo)}/commits/{commit}/status',
                                    params={'page': 1, 'limit': MAX_CHECKS})
    details = value.get('repository') if isinstance(value, dict) else None
    if (not isinstance(details, dict) or client.repo_info(details) != repo or value.get('sha') != commit):
        raise GiteaError('INVALID_REPOSITORY_CHECK_STATUS')
    state, rows = value.get('state'), value.get('statuses')
    if rows is None and value.get('total_count') == 0:
        rows = []
    count = headers.get('x-total-count')
    if (state not in STATES or not isinstance(rows, list) or len(rows) > MAX_CHECKS
            or type(value.get('total_count')) is not int or value['total_count'] != len(rows)
            or not isinstance(count, str) or not re.fullmatch(r'[0-9]{1,10}', count)
            or int(count) < len(rows)):
        raise GiteaError('INVALID_REPOSITORY_CHECK_STATUS')
    checks = []
    for row in rows:
        context = row.get('context') if isinstance(row, dict) else None
        if not isinstance(context, str) or row.get('status') not in STATES:
            raise GiteaError('INVALID_REPOSITORY_CHECK_STATUS')
        checks.append({'context': '受保护的检查名称' if _SECRET_CONTENT.search(context) else _text(context, 160),
                       'state': row['status']})
    total = int(count)
    truncated = total > len(checks)
    # The Gitea state aggregates the returned page, so ignore it if more checks exist.
    if truncated:
        state = 'unknown'
    elif total == 0:
        state = 'unreported'
    return {'commit': commit, 'state': state, 'total_count': total, 'checks': checks,
            'truncated': truncated, 'gate_eligible': False}


def _diff_path(label):
    if label == b'/dev/null':
        return ''
    if label.startswith(b'"b/') and label.endswith(b'"'):
        label, _ = codecs.escape_decode(label[3:-1])
    elif label.startswith(b'b/'):
        label = label[2:].removesuffix(b'\t')
    else:
        raise ValueError()
    path = label.decode('utf-8', 'replace')
    try:
        repository_content_path(path)
    except BoundaryError:
        return ''
    return path


def _checked_lines(patch):
    """Yield file numbers, safe display paths, added lines, and binary notices."""
    if patch and not patch.endswith(b'\n'):
        raise ValueError()
    line_number = old = new = files = 0
    path = ''
    has_new_path = binary = False
    for line in patch.split(b'\n')[:-1]:
        if line == b'\\ No newline at end of file':
            continue
        if old or new:
            kind = line[:1]
            old -= kind in (b' ', b'-')
            new -= kind in (b' ', b'+')
            if old < 0 or new < 0 or kind not in (b' ', b'-', b'+'):
                raise ValueError()
            if kind == b'+':
                yield files, path, line_number, line[1:].removesuffix(b'\r')
            line_number += kind != b'-'
        elif line.startswith(b'diff --git '):
            files += 1
            path = ''
            has_new_path = binary = False
        elif not files:
            raise ValueError()
        elif binary:
            continue
        elif line.startswith(b'Binary files ') or line == b'GIT binary patch':
            binary = True
            yield files, '', 0, None
        elif line.startswith(b'+++ '):
            path = _diff_path(line[4:])
            has_new_path = True
        elif (hunk := HUNK.fullmatch(line)) and has_new_path:
            counts = hunk.groups()
            old, line_number, new = int(counts[0] or b'1'), int(counts[1]), int(counts[2] or b'1')
        elif not line.startswith(FILE_METADATA):
            raise ValueError()
    if old or new:
        raise ValueError()


def repository_diff_check(client, repo, base, head):
    """Apply three fixed text rules to added lines in the requested commit comparison."""
    if not valid_ref(base) or not valid_ref(head):
        raise BoundaryError('INVALID_REF', 400)
    repo = client.repo_by_id(repo['id'])
    before, after = _resolve(client, repo, base), _resolve(client, repo, head)
    try:
        patch = b'' if before == after else client.diff(repo, before, after)
    except GiteaError as exc:
        if exc.code == 'RESPONSE_TOO_LARGE':
            raise BoundaryError('REPOSITORY_DIFF_TOO_LARGE', 422) from None
        raise
    if not isinstance(patch, bytes) or len(patch) > MAX_DIFF:
        raise GiteaError('REPOSITORY_DIFF_INVALID')
    findings = []
    found = checked = skipped = 0
    try:
        for index, path, line_number, content in _checked_lines(patch):
            if content is None:
                skipped += 1
                continue
            checked += 1
            rules = (('conflict_marker', CONFLICT_MARKER.match(content)),
                     ('trailing_whitespace', content.endswith((b' ', b'\t'))),
                     ('space_before_tab', SPACE_BEFORE_TAB.match(content)))
            for code, matches in rules:
                if matches:
                    found += 1
                    if len(findings) < MAX_FINDINGS:
                        findings.append({'file': index, 'path': path, 'line': line_number, 'code': code})
    except (ValueError, OverflowError):
        raise GiteaError('REPOSITORY_DIFF_INVALID') from None
    return {'base_commit': before, 'head_commit': after, 'state': 'issues' if found else 'clean',
            'binary_files_skipped': skipped, 'added_lines_checked': checked, 'total_findings': found,
            'findings': findings, 'truncated': found > len(findings), 'gate_eligible': False}
