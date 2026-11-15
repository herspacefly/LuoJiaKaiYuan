"""Ephemeral test CA; generated private bytes never enter checked-in evidence."""
from datetime import datetime,timedelta,timezone
import ipaddress
from pathlib import Path
from cryptography import x509
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def certificates(folder,server_ips=()):
    folder=Path(folder);folder.mkdir(mode=0o700,exist_ok=True)
    def key():return rsa.generate_private_key(public_exponent=65537,key_size=2048)
    root=key();name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'C04 temporary CA')])
    def builder(subject,pub):
        return x509.CertificateBuilder().subject_name(subject).issuer_name(name).public_key(pub).serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc)-timedelta(minutes=1)).not_valid_after(datetime.now(timezone.utc)+timedelta(hours=1))
    ca=builder(name,root.public_key()).add_extension(x509.BasicConstraints(ca=True,path_length=0),True).sign(root,hashes.SHA256())
    (folder/'ca.crt').write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    result={}
    for label,is_server in [('server',True),('worker',False),('other',False)]:
        private=key();subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,label)])
        b=builder(subject,private.public_key()).add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
        b=b.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH if is_server else ExtendedKeyUsageOID.CLIENT_AUTH]),False)
        if is_server:b=b.add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]+[x509.IPAddress(ipaddress.ip_address(ip)) for ip in server_ips]),False)
        cert=b.sign(root,hashes.SHA256());certfile=folder/(label+'.crt');keyfile=folder/(label+'.key')
        certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM));keyfile.write_bytes(private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));keyfile.chmod(0o600)
        result[label]={'cert':str(certfile),'key':str(keyfile),'fingerprint':cert.fingerprint(hashes.SHA256()).hex()}
    result['ca']=str(folder/'ca.crt');return result
