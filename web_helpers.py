"""In-memory adapters for the existing method-3 engine. No Streamlit dependency."""
import io, json, sys, time, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from cryptography.hazmat.primitives import serialization
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from chaos_image_encryption import crypto, core, metrics, attacks

MAX_ELEMENTS = 6_300_000  # e.g. 1920 x 1080 x 3
MAX_UPLOAD = 25 * 1024**2

def read_image(blob, strict=False):
    if not blob or len(blob) > MAX_UPLOAD:
        raise ValueError('File kosong atau melebihi 25 MiB.')
    with Image.open(io.BytesIO(blob)) as im:
        if strict and (im.format != 'PNG' or im.mode not in ('L','LA','RGB')):
            raise ValueError('Cipher image harus PNG lossless dengan mode L, LA atau RGB.')
        if im.mode in ('I','I;16','I;16B','I;16L','F'):
            raise ValueError('Citra high-bit-depth tidak didukung; konversi eksplisit ke 8-bit dahulu.')
        mode = im.mode if im.mode in ('L','LA','RGB') else 'RGB'
        if im.width * im.height * len(mode) > MAX_ELEMENTS:
            raise ValueError('Citra terlalu besar untuk demo web (maksimum 6,3 juta elemen 8-bit). Gunakan CLI untuk citra besar.')
        im.load()
        if im.mode != mode: im = im.convert(mode)
        return np.array(im, dtype=np.uint8), mode

def png(a):
    out=io.BytesIO(); Image.fromarray(a).save(out,format='PNG'); return out.getvalue()

def preview(a):
    im=Image.fromarray(a)
    if im.mode=='LA': return im.convert('RGBA')
    return im

def keypair(kind):
    key=crypto.generate(kind)
    return (key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()),
            key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))

def public(blob): return serialization.load_pem_public_key(blob)
def private(blob): return serialization.load_pem_private_key(blob,password=None)

def metadata(blob):
    if not blob or len(blob)>65536: raise ValueError('Metadata JSON harus berukuran maksimal 64 KiB.')
    m=json.loads(blob)
    if not isinstance(m,dict): raise ValueError('Metadata harus berbentuk objek JSON.')
    return m

def package(c,m):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('encrypted.png',png(c)); z.writestr('encrypted.json',json.dumps(m,indent=2))
    return out.getvalue()

def unpack(blob):
    if len(blob)>MAX_UPLOAD: raise ValueError('ZIP terlalu besar.')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        if sorted(names)!=['encrypted.json','encrypted.png']: raise ValueError('ZIP harus berisi encrypted.png dan encrypted.json saja.')
        if z.getinfo('encrypted.png').file_size>MAX_UPLOAD or z.getinfo('encrypted.json').file_size>65536:
            raise ValueError('Isi ZIP terlalu besar.')
        return read_image(z.read('encrypted.png'),strict=True)[0],metadata(z.read('encrypted.json'))

def warmup():
    a=np.arange(64,dtype=np.uint8).reshape(8,8); k=b'W'*32; n=b'N'*16
    core.transform(core.transform(a,k,n),k,n,True)

def timed(fn):
    start=time.perf_counter(); result=fn(); return result,(time.perf_counter()-start)*1000

def evaluate(a,c,d):
    if not a.shape==c.shape==d.shape: raise ValueError('Shape ketiga citra harus sama.')
    result={'entropy_original':metrics.entropy(a),'entropy_encrypted':metrics.entropy(c),
            **{'corr_'+k+'_original':v for k,v in metrics.correlations(a).items()},
            **{'corr_'+k+'_encrypted':v for k,v in metrics.correlations(c).items()},**metrics.quality(a,d)}
    return result

def sensitivity(a,c,m,priv,trials=3,seed=42):
    """Hold session key and nonce fixed for plaintext change; key-only change for key sensitivity."""
    nonce=crypto.unb64(m['nonce']); key=crypto.recover_session(m['crypto'],priv,nonce,crypto.unb64(m['wrapped']))
    rng=np.random.default_rng(seed); rows=[]
    for i in range(trials):
        changed=a.copy(); pos=int(rng.integers(a.size)); bit=int(rng.integers(8)); changed.flat[pos]^=1<<bit
        n,u=metrics.differential(c,core.transform(changed,key,nonce)); rows.append(dict(kind='plaintext',trial=i,position=pos,bit=bit,npcr_percent=n,uaci_percent=u))
        k=bytearray(key); pos=int(rng.integers(256)); k[pos//8]^=1<<(pos%8)
        n,u=metrics.differential(c,core.transform(a,bytes(k),nonce)); rows.append(dict(kind='key',trial=i,position=pos//8,bit=pos%8,npcr_percent=n,uaci_percent=u))
    return rows

def robustness(a,c,m,priv,seed=42):
    # Research only: authenticate original before entering this helper (demo roundtrip).
    nonce=crypto.unb64(m['nonce']); key=crypto.recover_session(m['crypto'],priv,nonce,crypto.unb64(m['wrapped']))
    rows=[]
    for attack,damaged in attacks.cases(c,np.random.default_rng(seed)):
        restored=core.transform(damaged,key,nonce,True)
        n,u=metrics.differential(c,damaged)
        rows.append(dict(attack=attack,cipher_npcr_percent=n,cipher_uaci_percent=u,**metrics.quality(a,restored)))
    return rows
