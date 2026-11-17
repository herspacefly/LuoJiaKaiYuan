"""Validate server-owned identity/target policy, never browser-submitted roles."""
from luojia_gitea.client import segment,repository_segment,GiteaError
from c04.ledger import require


def validate(value):
    require(type(value) is dict and set(value)=={'repositories','staff'},'NOT_CONFIGURED',503)
    repos=value['repositories'];staff=value['staff']
    require(type(repos) is dict and type(staff) is dict and len(repos)<=20 and len(staff)<=50,'NOT_CONFIGURED',503)
    def positive(raw):return type(raw) is str and raw.isascii() and raw.isdigit() and str(int(raw))==raw and 0<int(raw)<2**63
    for raw,row in repos.items():
        require(positive(raw) and type(row) is dict and set(row)=={'name','owner_id','custodian_id','custodian_login','restore_cap'},'NOT_CONFIGURED',503)
        require(type(row['owner_id']) is int and type(row['custodian_id']) is int and 0<row['owner_id']<2**63 and 0<row['custodian_id']<2**63 and row['owner_id']!=row['custodian_id'],'NOT_CONFIGURED',503)
        try:repository_segment(row['name']);segment(row['custodian_login'])
        except GiteaError:require(False,'NOT_CONFIGURED',503)
        cap=row['restore_cap'];require(type(cap) is dict and len(cap)<=30,'NOT_CONFIGURED',503)
        require(all(positive(k) and type(v) is str and v in ['read','write','admin'] for k,v in cap.items()),'NOT_CONFIGURED',503)
    for raw,row in staff.items():
        require(positive(raw) and type(row) is dict and set(row)=={'role','person','repositories'},'NOT_CONFIGURED',503)
        require(row['role'] in ['A','D'] and type(row['person']) is str and 1<=len(row['person'])<=100 and type(row['repositories']) is list,'NOT_CONFIGURED',503)
        require(all(type(rid) is int and str(rid) in repos for rid in row['repositories']),'NOT_CONFIGURED',503)
    return value
