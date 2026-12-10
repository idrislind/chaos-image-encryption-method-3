import numpy as np
from skimage.metrics import structural_similarity

def entropy(a):
    p=np.bincount(a.ravel(),minlength=256)/a.size; p=p[p>0]
    return float(-np.sum(p*np.log2(p)))
def differential(a,b):
    d=np.abs(a.astype(np.int16)-b.astype(np.int16))
    return float(np.mean(d!=0)*100),float(np.mean(d)/255*100)
def correlation(a,b):
    a=a.ravel(); b=b.ravel()
    if len(a)<2 or np.ptp(a)==0 or np.ptp(b)==0: return float('nan')
    return float(np.corrcoef(a,b)[0,1])
def correlations(a):
    return dict(h=correlation(a[:,:-1],a[:,1:]),v=correlation(a[:-1],a[1:]),d=correlation(a[:-1,:-1],a[1:,1:]))
def quality(a,b):
    mse=float(np.mean((a.astype(np.float64)-b)**2)); equal=bool(np.array_equal(a,b))
    win=min(7,min(a.shape[:2])); win-=1-win%2
    ssim=1.0 if equal else (float(structural_similarity(a,b,data_range=255,channel_axis=-1 if a.ndim==3 else None,win_size=win)) if win>=3 else float('nan'))
    return dict(mse_decrypted=mse,psnr_decrypted_db=float('inf') if mse==0 else float(10*np.log10(255**2/mse)),ssim_decrypted=ssim,pixel_equal=equal,pixel_error_rate=float(np.mean(a!=b)))
