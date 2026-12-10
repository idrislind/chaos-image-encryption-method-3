import numpy as np
from numba import njit
from .crypto import kdf

SIGMA=10.0; RHO=28.0; BETA=8.0/3.0; STEP=0.01; BURN=1000

@njit(cache=True,fastmath=False)
def derivative(x,y,z):
    return SIGMA*(y-x),x*(RHO-z)-y,x*y-BETA*z

@njit(cache=True,fastmath=False)
def rk4(x,y,z):
    h=STEP
    a,b,c=derivative(x,y,z)
    d,e,f=derivative(x+h*a/2,y+h*b/2,z+h*c/2)
    g,i,j=derivative(x+h*d/2,y+h*e/2,z+h*f/2)
    k,l,m=derivative(x+h*g,y+h*i,z+h*j)
    return x+h*(a+2*d+2*g+k)/6,y+h*(b+2*e+2*i+l)/6,z+h*(c+2*f+2*j+m)/6

@njit(cache=True,fastmath=False)
def generate(n,pixels,x,y,z):
    # Keep only X values needed for pixel permutation and compact Y/Z words.
    xs=np.empty(pixels,np.float64)
    ys=np.empty(n,np.uint32); zs=np.empty(n,np.uint32)
    for _ in range(BURN): x,y,z=rk4(x,y,z)
    for i in range(n):
        x,y,z=rk4(x,y,z)
        if not (np.isfinite(x) and np.isfinite(y) and np.isfinite(z)):
            raise ValueError('Non-finite Lorenz orbit')
        if i<pixels: xs[i]=x
        ys[i]=np.uint32(int(abs(y)*1e14) % 4294967296)
        zs[i]=np.uint32(int(abs(z)*1e14) % 4294967296)
    return xs,ys,zs

def initial(key,nonce,label):
    b=kdf(key,nonce,label,24)
    return tuple(0.1+0.8*((int.from_bytes(b[i:i+8],'big') >> 11)/2**53) for i in (0,8,16))
