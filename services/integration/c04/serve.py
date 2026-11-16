"""Trusted operator process; worker mode always requires a verified client CA."""
import argparse
from c04.app import create_app,channel_app,server

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--channel',choices=['events','worker'],required=True)
    p.add_argument('--port',type=int,required=True);p.add_argument('--cert',required=True);p.add_argument('--key',required=True)
    p.add_argument('--client-ca');a=p.parse_args()
    if a.channel=='worker' and not a.client_ca:p.error('worker channel requires --client-ca')
    if not 1024<=a.port<=65535:p.error('unprivileged loopback port required')
    app=create_app();server(channel_app(app,a.channel),a.port,a.cert,a.key,a.client_ca).serve_forever()
