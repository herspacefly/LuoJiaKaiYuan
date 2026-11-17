"""Disposable B05 Gitea API semantics probe; fixed private harmless repositories."""
import json,os,secrets,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'infra/runner'))
import actions_suite as b05

def main():
    report={'kind':'real_native_gitea_probe','source_base':os.environ['C09_SOURCE_SHA'],'status':'partial'}
    with tempfile.TemporaryDirectory(prefix='luojia-c09-native-') as tmp:
        fixture=b05.Fixture(Path(tmp))
        try:
            fixture.start();api=fixture.api
            users={}
            for name in ['c09-owner','c09-reader','c09-custodian']:
                api.call('POST','/admin/users',{'username':name,'email':name+'@example.invalid','password':secrets.token_hex(32),'must_change_password':False})
                token=fixture.cli(['admin','user','generate-access-token','--username',name,'--token-name','c09-ephemeral','--scopes','all','--raw']).strip()
                users[name]=b05.API(fixture.url,token)
            repo=users['c09-owner'].call('POST','/user/repos',{'name':'c09-fixed','private':True,'auto_init':True,'default_branch':'main'})
            rid=repo['id'];old='/repos/c09-owner/c09-fixed';new='/repos/c09-custodian/c09-fixed'
            api.call('PUT',old+'/collaborators/c09-reader',{'permission':'read'})
            api.call('POST',old+'/transfer',{'new_owner':'c09-custodian'})
            after=api.call('GET','/repositories/'+str(rid))
            report['transfer_immediate']=after['owner']['login']=='c09-custodian'
            if not report['transfer_immediate']:
                users['c09-custodian'].call('POST',old+'/transfer/accept')
            report['collaborators_after_transfer']=[u['login'] for u in api.call('GET',new+'/collaborators')]
            for name in ['c09-reader','c09-owner']:api.call('DELETE',new+'/collaborators/'+name)
            for name in ['c09-reader','c09-owner']:
                users[name].call('GET','/repositories/'+str(rid),expected=(404,))
            report['former_owner_and_reader_denied']=True
            api.call('POST',new+'/transfer',{'new_owner':'c09-owner'})
            after=api.call('GET','/repositories/'+str(rid));report['restore_immediate']=after['owner']['login']=='c09-owner'
            if not report['restore_immediate']:users['c09-owner'].call('POST',new+'/transfer/accept')
            users['c09-owner'].call('GET','/repositories/'+str(rid))
            users['c09-reader'].call('GET','/repositories/'+str(rid),expected=(404,))
            report['restore_owner_only']=True;report['status']='passed'
        except Exception as exc:
            report['error_type']=type(exc).__name__
            # B05 Refused only reports safe method/path/status; no token or body.
            if isinstance(exc,b05.demo.Refused):report['error']=str(exc)
        finally:report['cleanup']=fixture.close()
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report['status']!='passed'

if __name__=='__main__':sys.exit(main())
