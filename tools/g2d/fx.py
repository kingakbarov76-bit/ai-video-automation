"""Shared post-processing: soft bloom + vignette (cheap, numpy/PIL)."""
import numpy as np
from PIL import Image, ImageFilter
_vig={}
def post(im,bloom=0.55,vig=0.28):
    w,h=im.size
    small=im.resize((w//4,h//4),Image.BILINEAR)
    a=np.asarray(small).astype(np.float32)
    lum=a.max(2,keepdims=True); mask=np.clip((lum-150)/105,0,1); bright=a*mask
    b=Image.fromarray(bright.clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)).resize((w,h),Image.BILINEAR)
    b2=Image.fromarray(bright.clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)).resize((w,h),Image.BILINEAR)
    o=np.asarray(im).astype(np.float32)+bloom*np.asarray(b).astype(np.float32)+0.35*bloom*np.asarray(b2).astype(np.float32)
    k=(w,h)
    if k not in _vig:
        yy,xx=np.mgrid[0:h,0:w]; r=np.sqrt(((xx-w/2)/(w/2))**2+((yy-h/2)/(h/2))**2); _vig[k]=(1-vig*np.clip(r-0.45,0,1)**1.5)[...,None].astype(np.float32)
    o=o*_vig[k]
    return Image.fromarray(o.clip(0,255).astype(np.uint8))
