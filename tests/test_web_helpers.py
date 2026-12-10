import sys, json, io, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pytest
from PIL import Image
from web_helpers import (keypair,public,private,read_image,png,package,unpack,metadata,evaluate,sensitivity,robustness,core)

@pytest.mark.parametrize('kind',['rsa','ecc'])
@pytest.mark.parametrize('shape',[(12,13),(12,13,2),(12,13,3)])
def test_web_roundtrip(kind,shape):
    a=np.arange(np.prod(shape),dtype=np.uint8).reshape(shape)
    sk,pk=keypair(kind); original,mode=read_image(png(a)); assert np.array_equal(a,original)
    c,m=core.encrypt(original,kind,public(pk)); cc,mm=unpack(package(c,m)); assert np.array_equal(cc,c) and m==mm
    d=core.decrypt(cc,mm,private(sk)); assert evaluate(a,c,d)['pixel_equal']
    changed=cc.copy(); changed.flat[0]^=1
    with pytest.raises(ValueError,match='Integrity'): core.decrypt(changed,mm,private(sk))

def test_experiments():
    a=np.arange(256,dtype=np.uint8).reshape(16,16); sk,pk=keypair('ecc'); c,m=core.encrypt(a,'ecc',public(pk)); priv=private(sk)
    rows=sensitivity(a,c,m,priv,3); assert len(rows)==6 and all(0<=r['npcr_percent']<=100 for r in rows)
    rows=robustness(a,c,m,priv); assert len(rows)==13

def test_reject_invalid_uploads():
    b=io.BytesIO(); Image.new('RGB',(4,4)).save(b,'JPEG')
    with pytest.raises(ValueError,match='PNG'): read_image(b.getvalue(),True)
    with pytest.raises(ValueError): metadata(b'[]')
    b=io.BytesIO(); Image.new('RGB',(2000,2000)).save(b,'PNG')
    with pytest.raises(ValueError,match='terlalu besar'): read_image(b.getvalue())
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z: z.writestr('../evil','x')
    with pytest.raises(ValueError): unpack(b.getvalue())
