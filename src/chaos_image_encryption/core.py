"""Reconstructed two-round diffusion v3 equations; not bit-compatible with M1/M2."""
import hashlib, hmac, json, os
import numpy as np
from numba import njit
from .lorenz import generate,initial
from .crypto import kdf,b64,unb64,create_session,recover_session

VERSION='method-3-lorenz-v1'
MODES={2:1,3:None}

def validate(a):
    if a.dtype!=np.uint8 or a.ndim not in (2,3) or min(a.shape)<1 or (a.ndim==3 and a.shape[2] not in (2,3)):
        raise ValueError('Expected nonempty uint8 L, LA or RGB image')

@njit(cache=True,fastmath=False)
def diffuse(p,y,z,s,iv1,iv2):
    n=len(p); f=np.empty(n,np.uint8); c=np.empty(n,np.uint8); prev=iv1
    for i in range(n):
        w=int(y[i]); a=((w>>16)&255)|1
        v=(a*prev+int(s[int(p[i])^(w&255)])+((w>>8)&255))&255
        f[i]=v; prev=v
    prev=iv2
    for i in range(n-1,-1,-1):
        w=int(z[i]); b=((w>>16)&255)|1
        v=(b*prev+int(s[int(f[i])^(w&255)])+((w>>8)&255))&255
        c[i]=v; prev=v
    return c

@njit(cache=True,fastmath=False)
def undiffuse(c,y,z,inv,iv1,iv2):
    n=len(c); f=np.empty(n,np.uint8); p=np.empty(n,np.uint8)
    prev=iv2
    for i in range(n-1,-1,-1):
        w=int(z[i]); b=((w>>16)&255)|1
        v=(int(c[i])-b*prev-((w>>8)&255))&255
        f[i]=int(inv[v])^(w&255); prev=int(c[i])
    prev=iv1
    for i in range(n):
        w=int(y[i]); a=((w>>16)&255)|1
        v=(int(f[i])-a*prev-((w>>8)&255))&255
        p[i]=int(inv[v])^(w&255); prev=int(f[i])
    return p

def context(a): return ('/'.join(map(str,a.shape))).encode()
def material(key,nonce,shape,r,n,pixels):
    label=b'round/'+str(r).encode()+b'/'+shape
    xs,y,z=generate(n,pixels,*initial(key,nonce,label+b'/orbit'))
    secret=kdf(key,nonce,label+b'/sbox')
    # Deterministic keyed S-box: sort 256 independent SHA-256 digests.
    s=np.array(sorted(range(256),key=lambda i:hashlib.sha256(secret+bytes([i])).digest()),dtype=np.uint8)
    iv=kdf(key,nonce,label+b'/iv',2)
    return xs,y,z,s,iv

def transform(a,key,nonce,decrypt=False):
    validate(a)
    if len(key)!=32 or len(nonce)!=16: raise ValueError('Invalid key or nonce length')
    h,w=a.shape[:2]; m=h*w; channels=a.size//m; n=a.size; shape=context(a)
    data=np.ascontiguousarray(a).reshape(-1)
    if not decrypt:
        for r in (0,1):
            xs,y,z,s,iv=material(key,nonce,shape,r,n,m if r==0 else 0)
            if r==0:
                pi=np.argsort(xs,kind='stable'); data=data.reshape(m,channels)[pi].reshape(-1)
                del pi,xs
            data=diffuse(data,y,z,s,int(iv[0]),int(iv[1]))
            del y,z
    else:
        for r in (1,0):
            xs,y,z,s,iv=material(key,nonce,shape,r,n,m if r==0 else 0)
            inv=np.argsort(s).astype(np.uint8)
            data=undiffuse(data,y,z,inv,int(iv[0]),int(iv[1]))
            del y,z
            if r==0:
                pi=np.argsort(xs,kind='stable'); out=np.empty((m,channels),np.uint8)
                out[pi]=data.reshape(m,channels); data=out.reshape(-1)
    return data.reshape(a.shape)

def canonical(meta): return json.dumps(meta,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def tag(key,nonce,c,meta):
    h=hmac.new(kdf(key,nonce,b'authentication'),canonical(meta),hashlib.sha256)
    h.update(memoryview(np.ascontiguousarray(c)).cast('B')); return h.hexdigest()
def plain_digest(key,nonce,a):
    return hmac.new(kdf(key,nonce,b'reconstruction-check'),memoryview(np.ascontiguousarray(a)).cast('B'),hashlib.sha256).hexdigest()
def encrypt(a,kind,public):
    nonce=os.urandom(16); key,wrapped=create_session(kind,public,nonce)
    c=transform(a,key,nonce)
    meta=dict(version=VERSION,crypto=kind,nonce=b64(nonce),wrapped=b64(wrapped),shape=list(a.shape),reconstruction=plain_digest(key,nonce,a))
    meta['tag']=tag(key,nonce,c,meta); return c,meta

def decrypt(c,meta,private):
    validate(c)
    if meta.get('version')!=VERSION or list(c.shape)!=meta.get('shape'): raise ValueError('Version/shape mismatch')
    nonce=unb64(meta['nonce']); key=recover_session(meta['crypto'],private,nonce,unb64(meta['wrapped']))
    signed=dict(meta); expected=signed.pop('tag')
    if not hmac.compare_digest(tag(key,nonce,c,signed),expected): raise ValueError('Integrity verification failed (wrong key or modified ciphertext)')
    a=transform(c,key,nonce,True)
    if not hmac.compare_digest(plain_digest(key,nonce,a),meta['reconstruction']): raise ValueError('Reconstruction mismatch: possible incompatible floating-point implementation')
    return a
