from pathlib import Path
import cv2,numpy as np,json,csv,time
from scipy.interpolate import PchipInterpolator
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent
SCALE=.5
ref_full=cv2.imread(str(ROOT/'preview/frame_001s.png'))
ref=cv2.resize(ref_full,None,fx=SCALE,fy=SCALE)
gray=cv2.cvtColor(ref,cv2.COLOR_BGR2GRAY)
mask=np.zeros(gray.shape,np.uint8)
# Fixed clamp, sensor support and ruler; exclude the moving specimen and lower loading fixture.
cv2.rectangle(mask,(200,50),(1000,1220),255,-1)
cv2.rectangle(mask,(260,345),(560,1250),0,-1)
sift=cv2.SIFT_create(nfeatures=2400)
kp0,des0=sift.detectAndCompute(gray,mask)
bf=cv2.BFMatcher()
# Manually initialized optical centerline, in original oriented-frame pixels.
# The end positions remain reviewable rather than being treated as exact physical clamp boundaries.
control=np.array([[633,690],[652,720],[675,750],[690,780],[715,820],[735,880],[743,950],[744,1100],[750,1400],[758,1700],[759,2000],[763,2250],[759,2370]],float)
ys=np.linspace(control[0,1],control[-1,1],85)
xs=PchipInterpolator(control[:,1],control[:,0])(ys)
points_full=np.c_[xs,ys];p0=(points_full*SCALE).astype(np.float32).reshape(-1,1,2)

def analyze(full):
    small=cv2.resize(full,None,fx=SCALE,fy=SCALE);g=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
    kp,des=sift.detectAndCompute(g,None)
    good=[m for m,n in bf.knnMatch(des0,des,k=2) if m.distance<.70*n.distance]
    a=np.float32([kp[m.trainIdx].pt for m in good]);b=np.float32([kp0[m.queryIdx].pt for m in good])
    matrix,inlier=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=2,maxIters=4000,confidence=.995)
    assert matrix is not None and int(inlier.sum())>=12
    pred=cv2.transform(a.reshape(-1,1,2),matrix).reshape(-1,2)
    residual=np.linalg.norm(pred-b,axis=1)[inlier.ravel().astype(bool)]/SCALE
    stable=cv2.warpAffine(g,matrix,(gray.shape[1],gray.shape[0]))
    nxt,ok,err=cv2.calcOpticalFlowPyrLK(gray,stable,p0,None,winSize=(31,31),maxLevel=4,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,.001))
    back,ok2,err2=cv2.calcOpticalFlowPyrLK(stable,gray,nxt,None,winSize=(31,31),maxLevel=4,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,40,.001))
    fb=np.linalg.norm(back.reshape(-1,2)-p0.reshape(-1,2),axis=1)/SCALE
    valid=ok.ravel().astype(bool)&ok2.ravel().astype(bool)&(fb<3)&(err.ravel()<25)
    info=dict(matches=len(good),inliers=int(inlier.sum()),registration_median_residual_original_px=float(np.median(residual)),registration_p95_residual_original_px=float(np.percentile(residual,95)),affine_current_to_reference_half_pixels=matrix.tolist(),valid_points=int(valid.sum()),fb_median_original_px=float(np.median(fb[valid])) if valid.any() else None)
    return nxt.reshape(-1,2)/SCALE,valid,info,stable

if __name__=='__main__':
    out=ROOT/'tracking_preview';out.mkdir(exist_ok=True);info=[];tiles=[]
    for sec in [1,25,60,100,120,160,200]:
        frame=cv2.imread(str(ROOT/f'preview/frame_{sec:03d}s.png'))
        points,valid,meta,stable=analyze(frame)
        image=cv2.cvtColor(stable,cv2.COLOR_GRAY2BGR)
        for q,v in zip(points*SCALE,valid):cv2.circle(image,tuple(np.rint(q).astype(int)),3,(0,255,0) if v else (0,0,255),-1)
        # All panels use the same fixed reference-coordinate crop.
        crop=image[300:1330,275:575];cv2.imwrite(str(out/f'track_{sec:03d}s.png'),crop)
        im=Image.fromarray(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB));im.thumbnail((210,720));tile=Image.new('RGB',(230,750),'white');tile.paste(im,(10,25));ImageDraw.Draw(tile).text((5,5),f'{sec}s valid={valid.sum()}/85',fill='black');tiles.append(tile)
        info.append(dict(seconds=sec,**meta));print(sec,meta,flush=True)
    sheet=Image.new('RGB',(230*7,750),'#ddd')
    for i,im in enumerate(tiles):sheet.paste(im,(230*i,0))
    sheet.save(out/'tracking_contact.png');(out/'tracking_quality.json').write_text(json.dumps(info,indent=2))
