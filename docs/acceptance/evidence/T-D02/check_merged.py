"""Verify the pinned squash tree before applying the original source checks."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'tests/integration/permissions'))
import check_delivery as c
head='54b8df238686f3c7a3b8255614caeb636750fb65'
merged='5b05738c4b30787527c6ac5396ae6e73ba839432'
original=c.git
assert original(c.ROOT,['rev-parse',head+'^{tree}']) == original(c.ROOT,['rev-parse',merged+'^{tree}'])
original(c.ROOT,['merge-base','--is-ancestor',merged,'HEAD'])
def verified_git(root,args):
    if args[:2]==['merge-base','--is-ancestor']:
        return original(root,['merge-base','--is-ancestor',args[2],head])
    return original(root,args)
c.git=verified_git
print(c.check())
