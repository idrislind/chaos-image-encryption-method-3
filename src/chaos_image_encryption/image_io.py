from pathlib import Path
import numpy as np
from PIL import Image

def read(path,strict=False):
    with Image.open(path) as im:
        im.load()
        if im.mode not in ('L','LA','RGB'):
            if strict: raise ValueError('Cipher must have mode L, LA or RGB')
            if im.mode in ('I','I;16','I;16B','I;16L','F'): raise ValueError('High bit depth not supported; explicitly convert to 8-bit first')
            im=im.convert('RGB')
        return np.array(im,dtype=np.uint8)
def write(path,a):
    path=Path(path)
    if path.suffix.lower()!='.png': raise ValueError('Output must be PNG (lossless)')
    path.parent.mkdir(parents=True,exist_ok=True); Image.fromarray(a).save(path,format='PNG')
