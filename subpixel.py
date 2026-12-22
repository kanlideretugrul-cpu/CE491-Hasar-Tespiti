"""Experimental local half-contrast widths. A mask locates profiles only."""
import cv2
import numpy as np
from scipy.spatial import cKDTree

def measure(patch,mask,scale):
    if not np.isfinite(scale) or not 1/31<=scale<=1/14:return None
    gray=cv2.imdecode(np.frombuffer(patch,np.uint8),cv2.IMREAD_GRAYSCALE)
    if gray is None or gray.shape!=mask.shape:return None
    gray=cv2.GaussianBlur(gray.astype(np.float32),(3,3),.6)
    from skimage.morphology import skeletonize
    binary=(mask>0).astype(np.float32)
    if not 0<binary.mean()<.25: return None
    sk=skeletonize(binary>0)
    count=cv2.filter2D(sk.astype(np.uint8),-1,np.ones((3,3),np.uint8))
    good=sk & (count==3) & (cv2.dilate((count>3).astype('uint8'),np.ones((11,11),np.uint8))==0)
    points=np.argwhere(good)[:,::-1].astype(float)
    if len(points)<31 or len(points)>60000: return None
    tree=cKDTree(points)
    dist,ix=tree.query(points,31)
    local=points[ix]-points[:,None,:]
    local-=local.mean(axis=1,keepdims=True)
    eig,vec=np.linalg.eigh(local.transpose(0,2,1)@local)
    use=(dist[:,-1]<24)&(eig[:,1]>10*(eig[:,0]+.01))
    centers=points[use]
    normals=vec[use,:,0]
    if len(centers)<12: return None
    # Two independent local backgrounds just beyond the segmented stripe.
    radius=int(np.ceil(6/scale))
    axis=np.arange(-radius,radius+1,dtype=np.float32)
    # Check nearby orientations because local tangent estimation is noisy.
    initial=normals
    scans=[]
    for angle in np.deg2rad([0,-10,10,-20,20]):
        co,si=np.cos(angle),np.sin(angle)
        normals=initial@np.array([[co,-si],[si,co]])
        widths=[]
        for i in range(0,len(centers),256):
            pts=(centers[i:i+256,None,:]+normals[i:i+256,None,:]*axis[None,:,None]).astype('float32')
            f=cv2.remap(gray,pts,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=-1)
            maskline=cv2.remap(binary,pts,None,cv2.INTER_NEAREST)
            row=np.arange(len(f))
            dark=np.min(f[:,radius-2:radius+3],axis=1)
            span=np.zeros((len(row),3))
            ok=np.ones(len(row),bool)
            for sign in [-1,1]:
                side=f[:,radius::sign]
                m=maskline[:,radius::sign]
                k=(m<.5).argmax(axis=1)
                field=side[row[:,None],np.minimum(radius,k[:,None]+np.arange(3,11))]
                light=np.median(field,axis=1)
                ok &= (k>0)&(k+10<radius)&(field.min(1)>=0)&(light-dark>30)
                for idx,frac in enumerate((.4,.5,.6)):
                    threshold=dark+frac*(light-dark)
                    j=(side>=threshold[:,None]).argmax(1)
                    lo,hi=side[row,j-1],side[row,j]
                    ok &= (j>0)&(hi-lo>4)&(lo>=0)&(np.abs(j-k)<=np.maximum(5,k*.5))
                    span[:,idx]+=j-1+(threshold-lo)/np.maximum(hi-lo,1)
            span[~ok]=np.nan
            widths.append(span)
        widths=np.vstack(widths)
        scans.append(widths)
    scans=np.stack(scans)
    pick=np.argmin(np.nan_to_num(scans[:,:,1],nan=np.inf),axis=0)
    widths=scans[pick,np.arange(len(centers))]
    widths[~np.isfinite(scans[0,:,1])]=np.nan
    valid=np.isfinite(widths).all(1)
    if valid.sum()<12 or valid.mean()<.65:return None
    centers=centers[valid]
    distances,idx=cKDTree(centers).query(centers,5)
    med=np.median(widths[valid][idx],axis=1)
    good=distances[:,-1]<=4
    if good.sum()<12:return None
    m=int(np.argmax(np.where(good,med[:,1],-1)))
    if med[m,1]<4 or np.median(med[good,1])<4:return None
    maxima=med[good].max(0)*scale
    w=float(maxima[1])
    # Engineering screen only. Not a confidence interval.
    margin=max(scale,float(np.max(abs(maxima-w))))
    return dict(kart_tahmin_mm=w,tarama_payi_mm=margin,
                sinir_yakin=any(abs(w-t)<=margin for t in (.5,3.)),
                kesit_xy=centers[m].astype(int).tolist(),kesit_sayisi=int(good.sum()),
                profil_medyan_mm=float(np.median(med[good,1])*scale))
