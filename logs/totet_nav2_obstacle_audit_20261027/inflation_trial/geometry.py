"""Filled rectangle versus occupied/unknown grid-cell squares, offline only."""
import math

def overlap_grid(raw,res,x,y,theta,hx,hy):
    h,w=raw.shape;cs,sn=math.cos(theta),math.sin(theta);half=res/2
    bx=hx*abs(cs)+hy*abs(sn);by=hx*abs(sn)+hy*abs(cs)
    if x-bx<0 or y-by<0 or x+bx>w*res or y+by>h*res:return True,True
    xlo=max(0,math.floor((x-bx-half)/res));xhi=min(w-1,math.floor((x+bx+half)/res))
    ylo=max(0,math.floor((y-by-half)/res));yhi=min(h-1,math.floor((y+by+half)/res))
    collision=False;unknown=False
    for iy in range(ylo,yhi+1):
        for ix in range(xlo,xhi+1):
            v=raw[iy,ix]
            if v==0:continue
            dx=(ix+.5)*res-x;dy=(iy+.5)*res-y
            if (abs(dx)<=bx+half+1e-12 and abs(dy)<=by+half+1e-12
                and abs(dx*cs+dy*sn)<=hx+half*(abs(cs)+abs(sn))+1e-12
                and abs(-dx*sn+dy*cs)<=hy+half*(abs(cs)+abs(sn))+1e-12):
                collision|=v==254;unknown|=v==255
    return bool(collision),bool(unknown)
