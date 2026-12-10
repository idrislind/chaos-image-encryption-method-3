import io
import numpy as np
from PIL import Image,ImageFilter

def cases(c,rng):
    for ratio in (.01,.05,.1):
        a=c.copy(); v=a.ravel(); ix=rng.choice(v.size,max(1,int(v.size*ratio)),replace=False); v[ix]=rng.choice([0,255],len(ix)); yield f'salt_pepper_{ratio}',a
    for ratio in (.1,.25):
        a=c.copy(); h,w=a.shape[:2]; bh=max(1,int(h*ratio**.5)); bw=max(1,int(w*ratio**.5)); a[:bh,:bw]=0; yield f'block_erasure_{ratio}',a
    im=Image.fromarray(c)
    # Operate on each channel independently to preserve LA and RGB channel counts.
    for q in (90,70):
        def jpeg(ch):
            b=io.BytesIO(); ch.save(b,format='JPEG',quality=q); b.seek(0)
            with Image.open(b) as j: return j.copy()
        if im.mode=='RGB':
            b=io.BytesIO(); im.save(b,format='JPEG',quality=q); b.seek(0)
            with Image.open(b) as j: a=np.array(j)
        elif im.mode=='LA': a=np.stack([np.array(jpeg(ch)) for ch in im.split()],axis=-1)
        else: a=np.array(jpeg(im))
        yield f'jpeg_{q}',a
    for ang in (5,15): yield f'rotation_{ang}',np.array(im.rotate(ang,resample=Image.Resampling.BILINEAR,expand=False))
    for sigma in (1,2): yield f'gaussian_{sigma}',np.array(im.filter(ImageFilter.GaussianBlur(sigma)))
    for k in (3,5): yield f'median_{k}',np.array(im.filter(ImageFilter.MedianFilter(k)))
