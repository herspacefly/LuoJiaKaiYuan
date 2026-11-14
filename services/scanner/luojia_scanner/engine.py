"""Gitleaks object-text adapter; instantiate only INSIDE the B-approved scan container.

No checkout, Git invocation, archive extraction, network, shell or user config.
The controller must pin this package/profile/tool and provide trusted admission.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
import tomllib

from .objects import Rejected

PROFILES = Path(__file__).parent / 'profiles'
REPORT_LIMIT = 1024 * 1024


@dataclass(frozen=True)
class Profile:
    content: bytes
    digest: str
    rules: frozenset[str]
    tool_version: str


def profile():
    try:
        lock = json.loads((PROFILES / 'profile.lock.json').read_bytes())
        raw = (PROFILES / 'secret-v1.toml').read_bytes()
        config = tomllib.loads(raw.decode())
        ids = [r['id'] for r in config['rules']]
        if (hashlib.sha256(raw).hexdigest() != lock['profile_sha256'] or
            set(config) != {'title', 'rules'} or len(set(ids)) != len(ids) or
            set(ids) != set(lock['rule_ids']) or len(ids) != 7 or
            any(set(r) - {'id', 'regex', 'entropy', 'keywords'} for r in config['rules'])):
            raise Rejected('RULE_INTEGRITY')
        return Profile(raw, lock['profile_sha256'], frozenset(ids), lock['tool']['version'])
    except (OSError, ValueError, KeyError, TypeError):
        raise Rejected('RULE_INTEGRITY') from None


def normalize(rows, returncode, rules, content, max_findings):
    if not isinstance(rows, list) or len(rows) > max_findings:
        raise Rejected('REPORT_LIMIT')
    if (returncode == 0 and rows) or (returncode == 42 and not rows) or returncode not in (0, 42):
        raise Rejected('TOOL_FAILED')
    out = []
    lines = content.count(b'\n') + 1
    for row in rows:
        if not isinstance(row, dict):
            raise Rejected('INVALID_REPORT')
        rule, start, end = row.get('RuleID'), row.get('StartLine'), row.get('EndLine')
        if (not isinstance(rule, str) or rule not in rules or
            type(start) is not int or type(end) is not int or not 1 <= start <= end <= lines):
            raise Rejected('INVALID_REPORT')
        # Never copy Secret/Match/Line/File/Author/Email/Description/Fingerprint.
        out.append({'rule_id': rule, 'start_line': start, 'end_line': end})
    return out


def _child_limits():
    # Per process guard; container budget additionally limits total job storage.
    resource.setrlimit(resource.RLIMIT_FSIZE, (REPORT_LIMIT, REPORT_LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


class Gitleaks:
    """binary_sha256 is from the reviewed controller lock, never a user field.

    Image admission/cleanup/network/UID are enforced by B's controller outside
    this library. A matching hash is not a claim that such admission occurred.
    """
    def __init__(self, binary: Path, binary_sha256: str):
        self.binary = Path(binary)
        self.binary_sha256 = binary_sha256

    def verify(self):
        if (not self.binary.is_absolute() or self.binary.is_symlink() or
            not isinstance(self.binary_sha256, str) or len(self.binary_sha256) != 64):
            raise Rejected('TOOL_NOT_PINNED')
        try:
            if hashlib.sha256(self.binary.read_bytes()).hexdigest() != self.binary_sha256:
                raise Rejected('TOOL_INTEGRITY')
        except OSError:
            raise Rejected('TOOL_UNAVAILABLE') from None

    def scan(self, content: bytes, approved: Profile, seconds: float, max_findings: int):
        if seconds <= 0:
            raise Rejected('TIMEOUT')
        with tempfile.TemporaryDirectory(prefix='luojia-d08-') as directory:
            root = Path(directory)
            config = root / 'platform.toml'
            config.write_bytes(approved.content)
            config.chmod(0o400)
            ignore = root / 'empty.ignore'
            ignore.write_bytes(b'')
            ignore.chmod(0o400)
            report = root / 'report.json'
            command = [str(self.binary), 'stdin', '--config', str(config),
                       '--gitleaks-ignore-path', str(ignore), '--ignore-gitleaks-allow',
                       '--redact=100', '--no-banner', '--no-color', '--log-level', 'fatal',
                       '--exit-code', '42', '--report-format', 'json',
                       '--report-path', str(report), '--timeout', str(max(1, math.ceil(seconds))),
                       '--max-archive-depth', '0', '--max-decode-depth', '0']
            env = {'PATH': os.defpath, 'HOME': str(root), 'TMPDIR': str(root),
                   'XDG_CONFIG_HOME': str(root), 'LC_ALL': 'C.UTF-8',
                   'GOMAXPROCS': '1'}
            try:
                proc = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        start_new_session=True, preexec_fn=_child_limits)
                try:
                    proc.communicate(input=content, timeout=seconds)
                except BaseException:
                    # Reap the entire process group on timeout/cancellation.
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.communicate()
                    raise
            except subprocess.TimeoutExpired:
                raise Rejected('TIMEOUT') from None
            except OSError:
                raise Rejected('TOOL_UNAVAILABLE') from None
            if proc.returncode not in (0, 42):
                raise Rejected('TOOL_FAILED')
            try:
                if report.stat().st_size > REPORT_LIMIT:
                    raise Rejected('REPORT_LIMIT')
                rows = json.loads(report.read_bytes())
            except (OSError, ValueError, RecursionError):
                raise Rejected('INVALID_REPORT') from None
            return normalize(rows, proc.returncode, approved.rules, content, max_findings)

    def scan_many(self, items, approved: Profile, seconds: float, max_findings: int):
        """One process over flat OID-named text files, never repository paths.

        Each immutable object remains a separate file, so matches cannot cross
        object boundaries. All input limits/encodings are checked by objects.plan.
        """
        if seconds<=0:raise Rejected('TIMEOUT')
        with tempfile.TemporaryDirectory(prefix='luojia-d08-batch-') as directory:
            root=Path(directory);source=root/'objects';source.mkdir()
            mapping={}
            for item in items:
                target=source/item.oid
                target.write_bytes(item.body);target.chmod(0o400)
                mapping[str(target)]=item
            config=root/'platform.toml';config.write_bytes(approved.content);config.chmod(0o400)
            ignore=root/'empty.ignore';ignore.write_bytes(b'');ignore.chmod(0o400)
            report=root/'report.json'
            command=[str(self.binary),'dir',str(source),'--config',str(config),
                     '--gitleaks-ignore-path',str(ignore),'--ignore-gitleaks-allow',
                     '--redact=100','--no-banner','--no-color','--log-level','fatal',
                     '--exit-code','42','--report-format','json','--report-path',str(report),
                     '--timeout',str(max(1,math.ceil(seconds))),
                     '--max-archive-depth','0','--max-decode-depth','0','--max-target-megabytes','0']
            env={'PATH':os.defpath,'HOME':str(root),'TMPDIR':str(root),'XDG_CONFIG_HOME':str(root),
                 'LC_ALL':'C.UTF-8','GOMAXPROCS':'1'}
            try:
                proc=subprocess.Popen(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                      start_new_session=True,preexec_fn=_child_limits)
                try:proc.communicate(timeout=seconds)
                except BaseException:
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    proc.communicate();raise
            except subprocess.TimeoutExpired:raise Rejected('TIMEOUT') from None
            except OSError:raise Rejected('TOOL_UNAVAILABLE') from None
            if proc.returncode not in (0,42):raise Rejected('TOOL_FAILED')
            try:
                if report.stat().st_size>REPORT_LIMIT:raise Rejected('REPORT_LIMIT')
                rows=json.loads(report.read_bytes())
            except (OSError,ValueError,RecursionError):raise Rejected('INVALID_REPORT') from None
            if not isinstance(rows,list) or len(rows)>max_findings:raise Rejected('REPORT_LIMIT')
            if (proc.returncode==0 and rows) or (proc.returncode==42 and not rows):raise Rejected('TOOL_FAILED')
            grouped={item.oid:[] for item in items}
            for row in rows:
                if not isinstance(row,dict) or row.get('File') not in mapping:raise Rejected('INVALID_REPORT')
                grouped[mapping[row['File']].oid].append(row)
            return {item.oid:normalize(grouped[item.oid],42 if grouped[item.oid] else 0,
                                      approved.rules,item.body,max_findings) for item in items}
