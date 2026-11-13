"""Git SSH helper: strict known hosts and explicitly injected test identity only."""
import os
from pathlib import Path
import sys
identity=os.environ.get('C07_SSH_IDENTITY_FILE','')
known=os.environ.get('C07_SSH_KNOWN_HOSTS','')
if not identity or not known or not Path(identity).is_file() or not Path(known).is_file():
    sys.exit(2)
os.execv('/usr/bin/ssh',['ssh','-F',os.devnull,'-oBatchMode=yes','-oStrictHostKeyChecking=yes',
                       '-oIdentitiesOnly=yes','-oUserKnownHostsFile='+known,'-i',identity,*sys.argv[1:]])
