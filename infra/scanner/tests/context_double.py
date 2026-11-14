"""Inert tool bytes for context tests; never download or execute Gitleaks."""
from unittest.mock import patch

import prepare

INERT_TOOL = b'D08 TEST DOUBLE: not executable Gitleaks\n'


def prepare_context(destination, source_commit):
    # Only replace the external tool-byte boundary. Source/packet generation,
    # manifest hashing, file copying and controller admission remain real.
    with patch.object(prepare, 'verified_tool_bytes', return_value=INERT_TOOL):
        return prepare.prepare(destination, source_commit, require_committed=False)
