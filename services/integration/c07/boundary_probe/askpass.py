"""Git-only credential channel: never run by the evidence reporter."""
import os
import sys
prompt=' '.join(sys.argv[1:]).lower()
name='C07_GIT_USERNAME' if 'username' in prompt else 'C07_GIT_TOKEN'
value=os.environ.get(name,'')
if not value or any(c in value for c in '\r\n\0'):
    sys.exit(2)
sys.stdout.write(value+'\n')
