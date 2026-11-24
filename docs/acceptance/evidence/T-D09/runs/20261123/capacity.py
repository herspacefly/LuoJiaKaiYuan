"""Release unused root reserve on the exact owned CI ext4 volume, not platform data."""
from datetime import datetime, timezone
import fcntl, hashlib, json, os
from pathlib import Path
import stat, subprocess

REPORT=Path('/tmp/luojia-d09-capacity-20261123.json')
assert os.getuid()==0 and not REPORT.exists()
def out(args):return subprocess.check_output(args,text=True,timeout=30).strip()
def disk():
 s=os.statvfs('/var/lib/luojia-b04');return {'available':s.f_bavail*s.f_frsize,'free':s.f_bfree*s.f_frsize,'total':s.f_blocks*s.f_frsize}
def fields():
 raw=out(['/usr/sbin/tune2fs','-l','/dev/loop0'])
 return {line.split(':',1)[0].strip():line.split(':',1)[1].strip() for line in raw.splitlines() if ':' in line}
fd=os.open('/run/luojia-b04/controller.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
s=os.fstat(fd);assert stat.S_ISREG(s.st_mode) and s.st_uid==0 and not s.st_mode&0o077
fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
mount=json.loads(out(['findmnt','-J','--mountpoint','/var/lib/luojia-b04']))['filesystems'][0]
assert mount['source']=='/dev/loop0' and mount['fstype']=='ext4' and {'nosuid','nodev'}<=set(mount['options'].split(','))
assert out(['losetup','--noheadings','--output','BACK-FILE','/dev/loop0'])=='/var/lib/luojia-b04.ext4'
p=Path('/var/lib/luojia-b04.ext4');st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_size==2147483648
assert not out(['docker','-H','unix:///run/luojia-b04/docker.sock','ps','-aq'])
before=fields();assert before['Filesystem UUID']=='9e35c2a6-b540-4483-975e-166068db629d' and before['Reserved block count']=='26214'
files=[Path('/opt/luojia/b04-demo/infra/runner/runtime')/name for name in ('daemon.json','containerd.toml')]
hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
platform=out(['docker','ps','-q']).split();prior=disk()
out(['/usr/sbin/tune2fs','-r','0','/dev/loop0'])
after=fields();current=disk();assert after['Reserved block count']=='0' and current['available']>=268435456
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in hashes.items())
assert out(['docker','ps','-q']).split()==platform
result={'task_id':'T-D09','source_commit':'5ee484cac4582f8c2b517ab26d4b4df6b6311f58','checked_at':datetime.now(timezone.utc).isoformat(),'result':'PASS','authorization':'2026-11-23 current user: no unused repository/database storage reserve; autonomously finish D09','filesystem_uuid':before['Filesystem UUID'],'backing_file':str(p),'backing_file_bytes':st.st_size,'reserved_blocks_before':26214,'reserved_blocks_after':0,'block_size':int(after['Block size']),'disk_before':prior,'disk_after':current,'runtime_configuration_sha256':hashes,'runtime_configuration_unchanged':True,'platform_containers_preserved':platform,'images_deleted':0,'data_deleted':False,'required_free_bytes':268435456,'rollback_command':'tune2fs -r 26214 /dev/loop0 (only with idle owned CI runtime; recheck free space before jobs)'}
REPORT.write_text(json.dumps(result,indent=2)+'\n');REPORT.chmod(0o600)
