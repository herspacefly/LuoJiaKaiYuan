"""Read the exact PR state using a dedicated read-only Gitea client."""
from c03.app import BoundaryError
from c04.ledger import require
from luojia_gitea.client import GiteaError, repository_segment, segment


def _read(client, binding, policy):
    repo = policy['repositories'][str(binding['repository_id'])]
    path = f"/repos/{segment(repo['owner'])}/{repository_segment(repo['name'])}/pulls/{binding['pr_number']}"
    try:
        pull = client.get(path)
    except GiteaError as exc:
        if exc.status == 404:
            raise BoundaryError('STALE_CANDIDATE', 409) from None
        raise BoundaryError('PULL_STATE_UNAVAILABLE', 503) from None
    try:
        author, head, base = pull['user'], pull['head'], pull['base']
        repo_id = binding['repository_id']
        require(type(pull['number']) is int and pull['number'] == binding['pr_number']
                and type(author['id']) is int and author['id'] == binding['author_id']
                and type(head['repo_id']) is int and head['repo_id'] == repo_id
                and type(base['repo_id']) is int and base['repo_id'] == repo_id
                and 'refs/heads/' + head['ref'] == binding['head_ref']
                and 'refs/heads/' + base['ref'] == binding['target_ref']
                and head['sha'] == binding['head_sha'], 'STALE_CANDIDATE', 409)
    except (KeyError, TypeError, AttributeError):
        raise BoundaryError('PULL_STATE_UNAVAILABLE', 503) from None
    return pull


def verify_open(client, binding, policy):
    pull = _read(client, binding, policy)
    require(pull.get('state') == 'open' and pull.get('draft') is False and pull.get('merged') is False
            and pull['base'].get('sha') == binding['base_sha'], 'STALE_CANDIDATE', 409)


def verify_merged(client, binding, policy):
    """Reconcile API fields after the separate, trusted Git write and metadata update."""
    pull = _read(client, binding, policy)
    require(pull.get('state') == 'closed' and pull.get('merged') is True
            and pull.get('merge_commit_sha') == binding['candidate_oid']
            and pull['base'].get('sha') == binding['candidate_oid'], 'MERGE_NOT_CONFIRMED', 503)
    return {'pr_number': pull['number'], 'state': pull['state'], 'merged': pull['merged'],
            'merge_commit_sha': pull['merge_commit_sha'], 'target_sha': pull['base']['sha']}


class GiteaMergeComponent:
    """Confirm both the Git write and its Gitea record in a disposable fixture."""

    component_fixture = True
    scope = 'disposable-Gitea-component'

    def __init__(self, writer, reader, policy, record_merge, verify_storage):
        self.writer = writer
        self.reader = reader
        self.policy = policy
        self.record_merge = record_merge
        self.verify_storage = verify_storage

    def commit(self, binding, final_check):
        self.verify_storage()
        verify_open(self.reader, binding, self.policy)

        def check_locked_write():
            self.verify_storage()
            final_check()

        proof = self.writer.commit(binding, check_locked_write)
        require(proof.get('new_oid') == binding['candidate_oid']
                and proof.get('old_oid') == binding['base_sha']
                and proof.get('signature_verified') is True, 'ATOMIC_PROOF_INVALID', 503)
        self.verify_storage()
        self.record_merge(binding)
        readback = verify_merged(self.reader, binding, self.policy)
        self.verify_storage()
        return {**proof, 'scope': self.scope, 'gitea_readback': readback}
