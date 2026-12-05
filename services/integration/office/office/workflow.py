"""Permission- and version-aware Office open/save orchestration.

Adapters supply Gitea I/O and durable edit-session storage.  Keeping this
workflow independent makes the conflict and permission rules testable without
pretending that a protocol double is a real Gitea or ONLYOFFICE deployment.
"""
from dataclasses import dataclass, replace
import re

from .core import (CallbackAction, MAX_FILE_BYTES, OfficeBoundaryError,
                   OfficeTarget, build_editor_config, draft_document_key)


def _fail(code):
    raise OfficeBoundaryError(code)


def _repository(value, expected_id, *, write=False):
    if not isinstance(value, dict) or value.get('id') != expected_id:
        _fail('REPOSITORY_NOT_FOUND')
    permissions = value.get('permissions')
    owner = value.get('owner')
    if (not isinstance(permissions, dict) or permissions.get('pull') is not True
            or not isinstance(owner, dict) or not isinstance(owner.get('login'), str)
            or not isinstance(value.get('name'), str)):
        _fail('REPOSITORY_NOT_FOUND')
    if write and permissions.get('push') is not True:
        _fail('REPOSITORY_NOT_FOUND')
    return permissions.get('push') is True


def _target(repository_id, branch, path, metadata):
    if (not isinstance(metadata, dict) or metadata.get('type') != 'file'
            or metadata.get('path') != path):
        _fail('FILE_NOT_FOUND')
    size = metadata.get('lfs_size')
    if type(size) is not int:
        size = metadata.get('size')
    return OfficeTarget(repository_id=repository_id, branch=branch, path=path,
                        blob_sha=metadata.get('sha'), size=size)


@dataclass(frozen=True)
class EditSession:
    id: str
    user_id: int
    repository_id: int
    branch: str
    path: str
    opened_blob_sha: str
    current_blob_sha: str
    document_key: str
    editable: bool
    expires: int
    manual_save: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', self.id):
            _fail('INVALID_SESSION')
        target = OfficeTarget(self.repository_id, self.branch, self.path,
                              self.opened_blob_sha, 0)
        key = draft_document_key(target, self.id) if self.manual_save else target.document_key
        if (not isinstance(self.current_blob_sha, str)
                or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', self.current_blob_sha)
                or self.document_key != key or type(self.editable) is not bool
                or type(self.user_id) is not int or self.user_id <= 0 or type(self.expires) is not int):
            _fail('INVALID_SESSION')


def open_document(adapter, *, repository_id, branch, path, user_id, user_name,
                  session_id, read_capability, public_origin, jwt_secret, expires,
                  storage_origin=None, manual_save=False):
    """Revalidate access, read immutable metadata, and return editor config/session."""
    repository = adapter.repository(repository_id)
    editable = _repository(repository, repository_id)
    metadata = adapter.file_metadata(repository, branch, path)
    target = _target(repository_id, branch, path, metadata)
    manual_save = manual_save and editable
    key = draft_document_key(target, session_id) if manual_save else target.document_key
    session = EditSession(id=session_id, user_id=user_id, repository_id=repository_id,
        branch=branch, path=path, opened_blob_sha=target.blob_sha,
        current_blob_sha=target.blob_sha, document_key=key,
        editable=editable, expires=expires, manual_save=manual_save)
    config = build_editor_config(target, title=path.rsplit('/', 1)[-1],
        user_id=user_id, user_name=user_name, session_id=session_id,
        read_capability=read_capability, public_origin=public_origin,
        jwt_secret=jwt_secret, expires=expires, editable=editable,
        storage_origin=storage_origin, manual_save=manual_save)
    return session, config


def save_document(adapter, session, content, action, *, message=None):
    """Create one Git commit unless permission/version/size changed.

    The adapter must perform its update with the supplied expected SHA in the
    same Gitea Contents API request.  This final server-side precondition closes
    the race between the metadata read below and the write.
    """
    if not isinstance(session, EditSession) or action not in (
            CallbackAction.SAVE_FINAL, CallbackAction.SAVE_FORCE):
        _fail('INVALID_SAVE')
    if not session.editable:
        _fail('READ_ONLY_SESSION')
    if not isinstance(content, bytes) or len(content) > MAX_FILE_BYTES:
        _fail('FILE_TOO_LARGE')
    repository = adapter.repository(session.repository_id)
    _repository(repository, session.repository_id, write=True)
    current = _target(session.repository_id, session.branch, session.path,
                      adapter.file_metadata(repository, session.branch, session.path))
    if current.blob_sha != session.current_blob_sha:
        _fail('VERSION_CONFLICT')
    # Office files entered through the browser LFS path.  Saving must replace
    # the LFS object and commit a new pointer, never inflate Git history with
    # the edited binary itself.
    updated = adapter.update_lfs_file(repository, session.branch, session.path,
        content, expected_blob_sha=session.current_blob_sha,
        message=message or 'docs: 在线保存 ' + session.path.rsplit('/', 1)[-1])
    if (not isinstance(updated, dict) or not isinstance(updated.get('sha'), str)
            or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', updated['sha'])):
        _fail('INVALID_SAVE_RESPONSE')
    return replace(session, current_blob_sha=updated['sha'])
