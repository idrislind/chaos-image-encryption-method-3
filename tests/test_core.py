import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import pytest
from chaos_image_encryption.crypto import generate,create_session,recover_session
from chaos_image_encryption.core import transform,encrypt,decrypt
from chaos_image_encryption.lorenz import rk4
from chaos_image_encryption.metrics import differential,quality,entropy
from chaos_image_encryption.attacks import cases
from chaos_image_encryption.image_io import read,write

@pytest.mark.parametrize('shape',[(1,1),(17,19),(19,17,2),(16,17,3)])
def test_roundtrip(shape):
    a=np.random.default_rng(3).integers(0,256,shape,dtype=np.uint8); k=b'k'*32; n=b'n'*16
    c=transform(a,k,n); assert np.array_equal(c,transform(a,k,n)); assert np.array_equal(a,transform(c,k,n,True))
@pytest.mark.parametrize('kind',['rsa','ecc'])
def test_hybrid(kind,tmp_path):
    key=generate(kind); a=np.arange(300,dtype=np.int64).astype(np.uint8).reshape(10,10,3); c,m=encrypt(a,kind,key.public_key()); p=tmp_path/'cipher.png'; write(p,c); assert np.array_equal(a,decrypt(read(p,True),m,key))
    c.flat[0]^=1
    with pytest.raises(ValueError): decrypt(c,m,key)
    c.flat[0]^=1
    with pytest.raises(ValueError): decrypt(c,m,generate(kind))
    m['shape']=[1,300]
    with pytest.raises(ValueError): decrypt(c,m,key)
def test_rk4():
    assert np.allclose(rk4(1.,1.,1.),[1.01256719,1.2599178,.98489097],rtol=1e-7)
def test_metrics():
    a=np.arange(256,dtype=np.uint8).reshape(16,16); assert entropy(a)==8; assert differential(a,a)==(0,0); assert quality(a,a)['ssim_decrypted']==1
    assert differential(np.zeros((4,4),np.uint8),np.full((4,4),255,np.uint8))==(100,100)
@pytest.mark.parametrize('shape',[(16,16),(16,16,2),(16,16,3)])
def test_attacks(shape):
    a=np.random.default_rng(4).integers(0,256,shape,dtype=np.uint8)
    assert all(x.shape==a.shape for _,x in cases(a,np.random.default_rng(3)))
