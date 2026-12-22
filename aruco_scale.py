"""CE491 4.2. Planar calibration in the original image, local output only."""
import cv2
import numpy as np
from PIL import Image, ImageOps
import io

MARKER_ID = 23
SIDE = 50.0
MIN_PPM = 15.0  # Experimental acquisition limit, not an accuracy guarantee.
DIRECTIONS = ("Sağ", "Alt", "Sol", "Üst")

def dictionary():
    return cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)

def corners(gray):
    params=cv2.aruco.DetectorParameters()
    detector=cv2.aruco.ArucoDetector(dictionary(),params)
    # Detect on a preview and refine coordinates on original pixels.
    h,w=gray.shape
    scale=min(1.,1800/max(h,w))
    small=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA) if scale<1 else gray
    boxes,ids,_=detector.detectMarkers(small)
    # OpenCV 4.x returns (N, 1), 5.x can return (N,).
    marker_ids = np.asarray(ids).reshape(-1) if ids is not None else np.empty(0, dtype=int)
    if marker_ids.size != 1 or int(marker_ids[0]) != MARKER_ID or len(boxes) != 1:
        raise ValueError("Tek bir CE491 kartı (ID 23) gerekli. Dört köşe ve beyaz kenar görünmeli.")
    pts=boxes[0].reshape(4,2).astype(np.float32)
    pts=(pts+.5)*np.float32([w/small.shape[1],h/small.shape[0]])-.5
    if not cv2.isContourConvex(pts) or min(np.linalg.norm(np.roll(pts,1,0)-pts,axis=1))<SIDE*MIN_PPM*.65:
        raise ValueError("Kart küçük veya açı fazla. Daha yakın ve dik bir çekim gerekli.")
    cv2.cornerSubPix(gray,pts,(7,7),(-1,-1),(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,.01))
    return pts

def rectify(data,direction="Sağ"):
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>40_000_000 or min(im.size)<32:
            raise ValueError("Görsel boyutu uygun değil.")
        rgb=np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    pts=corners(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY))
    # Marker-local axes rotate with the card. Card is 70 mm square.
    pts=np.roll(pts,-DIRECTIONS.index(direction),axis=0)
    square=np.float32([[0,0],[SIDE,0],[SIDE,SIDE],[0,SIDE]])
    H=cv2.getPerspectiveTransform(square,pts)
    def project(xy):
        return cv2.perspectiveTransform(np.float64(xy).reshape(1,-1,2),H)[0]
    # 50 x 50 mm patch starting 3 mm beyond trimmed card.
    grid=np.mgrid[63:113:7j,0:50:7j].reshape(2,-1).T
    den=grid@H[2,:2]+H[2,2]
    if np.min(den)<=.1: raise ValueError("Perspektif aşırı. Daha dik çekin.")
    image_pts=project(grid)
    h,w=rgb.shape[:2]
    if not ((image_pts>=2).all() and (image_pts<[w-2,h-2]).all()):
        raise ValueError("Ölçüm alanı kadraj dışında. Kart yönünü kontrol edin veya daha geniş çekin.")
    J=np.stack([(project(grid+offset)-image_pts)*100 for offset in ([.01,0],[0,.01])],axis=2)
    sv=np.linalg.svd(J,compute_uv=False)
    density=float(sv.min())
    if density<MIN_PPM or sv.max()/density>1.8:
        raise ValueError(f"Örnekleme yetersiz veya perspektif fazla ({density:.1f} px/mm). Daha yakın ve dik çekin.")
    n=int(min(30.,density)*50)
    src=np.float32(project([[63,0],[113,0],[113,50],[63,50]]))
    M=cv2.getPerspectiveTransform(src,square*(n/50))
    patch=cv2.warpPerspective(rgb,M,(n,n),flags=cv2.INTER_LINEAR)
    preview=cv2.resize(rgb,(round(w*1000/max(w,h)),round(h*1000/max(w,h))),interpolation=cv2.INTER_AREA)
    for poly,color in [(pts,(255,165,0)),(src,(0,180,150))]:
        cv2.polylines(preview,[np.int32(poly*1000/max(w,h))],True,color,3)
    buffer=io.BytesIO()
    Image.fromarray(patch).save(buffer,format="PNG")
    return buffer.getvalue(),50/n,dict(_preview=preview,aruco_id=MARKER_ID,
        kaynak_min_px_mm=density,alan_yonu=direction,alan_mm=50,
        alan_koseleri=src.tolist(),kaynak_boyut=f"{w}x{h}")

def transverse(mask,scale):
    """Local perpendicular chords. A maximum must be supported by nearby sections."""
    from skimage.morphology import skeletonize
    from scipy.spatial import cKDTree
    binary=(mask>0).astype(np.float32)
    if not 0<binary.mean()<.25: return None
    sk=skeletonize(binary>0)
    count=cv2.filter2D(sk.astype(np.uint8),-1,np.ones((3,3),np.uint8))
    good=sk & (count==3) & (cv2.dilate((count>3).astype('uint8'),np.ones((11,11),np.uint8))==0)
    points=np.argwhere(good)[:,::-1].astype(float)
    if len(points)<12 or len(points)>60000: return None
    tree=cKDTree(points)
    dist,ix=tree.query(points,11)
    local=points[ix]-points[:,None,:]
    eig,vec=np.linalg.eigh(local.transpose(0,2,1)@local)
    use=(dist[:,-1]<9)&(eig[:,1]>10*(eig[:,0]+.01))
    centers=points[use]
    normals=vec[use,:,0]
    if len(centers)<12: return None
    # March to each 0.5 mask boundary. Reject censored and truncated chords.
    ts=np.arange(0,6/scale+.25,.25,dtype=np.float32)
    lengths=[]
    for sign in (-1,1):
        values=[]
        for i in range(0,len(centers),512):
            coords=centers[i:i+512,None,:]+sign*normals[i:i+512,None,:]*ts[None,:,None]
            samples=cv2.remap(binary,coords.astype('float32'),None,cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT,borderValue=-10)
            k=(samples<=.5).argmax(1)
            row=np.arange(len(k))
            lo,hi=samples[row,k-1],samples[row,k]
            d=ts[k-1]+.25*(lo-.5)/np.maximum(lo-hi,1e-6)
            d[(k==0)|(hi<0)]=np.nan
            values.extend(d)
        lengths.append(np.asarray(values))
    widths=lengths[0]+lengths[1]
    finite=np.isfinite(widths)
    if finite.sum()<12 or finite.mean()<.95:
        return None
    centers,widths=centers[finite],widths[finite]
    distances,idx=cKDTree(centers).query(centers,5)
    med=np.median(widths[idx],axis=1)
    valid=distances[:,-1]<=4
    if valid.sum()<12:return None
    m=int(np.argmax(np.where(valid,med,-1)))
    if med[m]<4:return None
    return dict(en_genis_mm=float(med[m]*scale),kesit_sayisi=int(valid.sum()),
                kesit_xy=centers[m].astype(int).tolist(),kesit_p95_mm=float(np.percentile(med[valid],95)*scale))

def edge_mask(patch,mask):
    """Experimental comparison for dark cracks on lighter concrete."""
    gray=cv2.imdecode(np.frombuffer(patch,np.uint8),cv2.IMREAD_GRAYSCALE)
    a=cv2.GaussianBlur(gray,(3,3),.65).astype(np.float32)
    region=mask>0
    if not 0<region.mean()<.25:return None
    ring=(cv2.dilate(region.astype(np.uint8),np.ones((15,15),np.uint8))>0)&~region
    if not ring.any():return None
    dark=np.percentile(a[region],20)
    light=np.median(a[ring])
    if light-dark<30:return None
    zone=cv2.dilate(region.astype(np.uint8),np.ones((5,5),np.uint8))>0
    raw=((a<(dark+light)/2)&zone).astype(np.uint8)
    n,labels,stats,_=cv2.connectedComponentsWithStats(raw)
    keep=stats[:,cv2.CC_STAT_AREA]>=40
    keep[0]=False
    return keep[labels]

def analyze_card(engine,data,direction):
    patch,scale,info=rectify(data,direction)
    out=engine.analyze(patch,scale,visuals=True)
    out.update(info)
    out['otomatik_aday_mm']=None
    from subpixel import measure
    out['yontem']='subpixel'
    section=measure(patch,out['_mask'],scale)
    if section:
        out.update(section)
        cv2.circle(out['_overlay'],tuple(section['kesit_xy']),22,(0,220,190),3)
    else:
        out['olcum_adayi_uygun']=False
    return out
