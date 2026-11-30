#!/usr/bin/env python3
"""Only Git calls this helper. Never log the prompt or the credential."""
import os
import sys
prompt = ' '.join(sys.argv[1:]).lower()
key = 'LJ_GIT_USERNAME' if 'username' in prompt else 'LJ_GIT_TOKEN'
value = os.environ.get(key, '')
if not value or any(c in value for c in '\r\n\0'):
    sys.exit(1)
sys.stdout.write(value + '\n')
