import os, base64
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, x25519, padding
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

INFO=b'chaos-image/method-3/lorenz-v1/'
def kdf(key, nonce, label, size=32):
    return HKDF(algorithm=hashes.SHA256(),length=size,salt=nonce,info=INFO+label).derive(key)
def b64(b): return base64.b64encode(b).decode('ascii')
def unb64(s): return base64.b64decode(s,validate=True)
def oaep(): return padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None)
def generate(kind):
    if kind=='rsa': return rsa.generate_private_key(public_exponent=65537,key_size=3072)
    if kind=='ecc': return x25519.X25519PrivateKey.generate()
    raise ValueError('Unknown crypto mode')
def save_keys(kind, directory):
    d=Path(directory); d.mkdir(parents=True,exist_ok=True)
    private=generate(kind)
    with os.fdopen(os.open(d/'private.pem',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    (d/'public.pem').write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
def load_public(path): return serialization.load_pem_public_key(Path(path).read_bytes())
def load_private(path): return serialization.load_pem_private_key(Path(path).read_bytes(),password=None)
def create_session(kind, public, nonce):
    if kind=='rsa' and isinstance(public,rsa.RSAPublicKey) and public.key_size==3072:
        key=os.urandom(32); material=public.encrypt(key,oaep())
    elif kind=='ecc' and isinstance(public,x25519.X25519PublicKey):
        ephemeral=x25519.X25519PrivateKey.generate()
        key=kdf(ephemeral.exchange(public),nonce,b'ecdh-session')
        material=ephemeral.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    else: raise ValueError('Key type/size does not match crypto mode')
    return key,material
def recover_session(kind, private, nonce, material):
    if kind=='rsa' and isinstance(private,rsa.RSAPrivateKey) and private.key_size==3072:
        key=private.decrypt(material,oaep())
    elif kind=='ecc' and isinstance(private,x25519.X25519PrivateKey):
        key=kdf(private.exchange(x25519.X25519PublicKey.from_public_bytes(material)),nonce,b'ecdh-session')
    else: raise ValueError('Key type/size does not match crypto mode')
    if len(key)!=32: raise ValueError('Invalid session key size')
    return key
