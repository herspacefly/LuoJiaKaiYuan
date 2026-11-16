"""Bind synchronous Runner cleanup to a newly replaced, private local receipt.

This is trusted control-plane evidence; it is never read from a CI workspace.
Holding the old file open prevents inode reuse from looking like replacement.
"""
import hashlib
import json
import os
from pathlib import Path
import stat


class SessionReceiptError(RuntimeError):
    """A cleanup-evidence failure must not be caught as expected Runner exit."""


def summary_digest(summary):
    return hashlib.sha256(json.dumps(summary, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_summary(summary):
    if (type(summary) is not dict or summary.get('version') != 'tb05-session-cleanup-v1'
            or summary.get('result') != 'PASS' or summary.get('errors') != []
            or 'original_error_class' not in summary
            or not (summary['original_error_class'] is None or type(summary['original_error_class']) is str)):
        raise SessionReceiptError('Runner session cleanup failed or incomplete')


def bind_receipt(report, receipt):
    validate_summary(report.get('session_cleanup'))
    if (receipt.get('fresh_for_invocation') is not True
            or report['session_cleanup'] != receipt.get('summary')
            or summary_digest(report['session_cleanup']) != receipt.get('summary_sha256')):
        raise SessionReceiptError('Runner task and final session receipt disagree')
    report['session_cleanup_receipt'] = receipt
    return report


class SessionReceipt:
    def __init__(self, path):
        self.path = Path(path)
        self.previous_fd = None
        self.previous_identity = None

    def open_private(self):
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not (stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and info.st_mode & 0o077 == 0 and info.st_nlink == 1 and info.st_size <= 65536):
                raise SessionReceiptError('Runner cleanup receipt is not a bounded private regular file')
            return fd, info
        except BaseException:
            os.close(fd)
            raise

    def __enter__(self):
        try:
            self.previous_fd, info = self.open_private()
            self.previous_identity = [info.st_dev, info.st_ino]
        except FileNotFoundError:
            pass
        return self

    def collect(self):
        try:
            fd, info = self.open_private()
        except OSError as error:
            raise SessionReceiptError('Runner final session receipt missing or unreadable') from error
        try:
            identity = [info.st_dev, info.st_ino]
            if identity == self.previous_identity:
                raise SessionReceiptError('Runner final session receipt was not replaced for this invocation')
            raw = os.read(fd, 65537)
            if len(raw) > 65536:
                raise SessionReceiptError('Runner cleanup receipt exceeds bound')
            def unique(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise SessionReceiptError('Runner cleanup receipt contains duplicate keys')
                    result[key] = value
                return result
            summary = json.loads(raw, object_pairs_hook=unique)
            validate_summary(summary)
            return {'version': 'd04-session-receipt-v1', 'fresh_for_invocation': True,
                    'previous_identity': self.previous_identity, 'identity': identity,
                    'file_sha256': hashlib.sha256(raw).hexdigest(),
                    'summary_sha256': summary_digest(summary), 'summary': summary}
        finally:
            os.close(fd)

    def __exit__(self, *args):
        if self.previous_fd is not None:
            os.close(self.previous_fd)
