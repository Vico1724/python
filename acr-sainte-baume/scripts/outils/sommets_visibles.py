import rasterio, numpy as np, csv, sys, math
from scipy import ndimage
from pyproj import Transformer
sys.stdout.reconfigure(encoding='utf-8')
src=rasterio.open('data/raw/lointain/rgealti_25m.tif'); Z=src.read(1).astype(float); tr=src.transform
Z[Z<-100]=np.nan
print('dem', Z.shape, tr.a, src.bounds)
axe=np.array([[float(r['x_axe']),float(r['y_axe']),float(r.get('pk_m',0) or 0)] for r in csv.DictReader(open('data/processed/chaussee_precise.csv',encoding='utf-8'))])
obs=axe[::max(1,len(axe)//70)]
def z(x,y):
    c=(x-tr.c)/tr.a; l=(y-tr.f)/tr.e
    return ndimage.map_coordinates(np.nan_to_num(Z,nan=-999),[l,c],order=1,mode='nearest')
Zf=np.nan_to_num(Z,nan=-999)
mx=ndimage.maximum_filter(Zf,size=81)  # ~2 km
pk=np.argwhere((Zf==mx)&(Zf>300))
peaks=[]
for l,c in pk:
    x=tr.c+(c+.5)*tr.a; y=tr.f+(l+.5)*tr.e; h=Zf[l,c]
    d=np.hypot(obs[:,0]-x,obs[:,1]-y)
    if d.min()>30000: continue
    vis=0
    for (ox,oy,_),dd in zip(obs,d):
        n=int(dd/25)+2; t=np.linspace(0,1,n)[1:-1]
        xs=ox+(x-ox)*t; ys=oy+(y-oy)*t
        oz=z(np.array([ox]),np.array([oy]))[0]+1.5
        curv=(t*dd)*(dd-t*dd)*(1-0.13)/(2*6371000)
        line=oz+(h-oz)*t - 0  # straight line
        terr=z(xs,ys)+curv
        if np.all(terr<=line-2): vis+=1
    if vis: peaks.append((h,x,y,d.min(),vis/len(obs)))
T=Transformer.from_crs(2154,4326,always_xy=True)
peaks.sort(key=lambda p:-p[4]*p[0])
for h,x,y,dm,v in peaks[:45]:
    lo,la=T.transform(x,y); print(f"{h:6.0f} m  {la:.4f},{lo:.4f}  dist_min {dm/1000:5.1f} km  vu depuis {100*v:3.0f}% du parcours")
