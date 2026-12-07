from pathlib import Path
import sys,json,csv,cv2,numpy as np
from scipy.interpolate import PchipInterpolator

ROOT=Path(__file__).resolve().parent
OLD=Path('/workspace/pme_video_t1_zs20_20261207')
sys.path.insert(0,str(OLD))
from track_shape import sift,kp0,des0,bf

# The user selected the broad left face (red region), excluding the narrow right depth face.
# A's image height is A1 (830), and its lateral position is A2 (721).
edge_control=np.array([
 [830,700,742],[900,702,746],[1000,706,749],[1100,708,752],
 [1300,715,756],[1500,723,759],[1700,729,761],[1900,733,764],
 [2050,735,765],[2200,735,764],[2300,736,763],[2360,734,760],[2370,734,758]
],float)
Y=np.linspace(830,2370,78)
left=PchipInterpolator(edge_control[:,0],edge_control[:,1])(Y)
right=PchipInterpolator(edge_control[:,0],edge_control[:,2])(Y)
fractions=np.array([0,.25,.5,.75,1.])
seed_full=np.stack([np.c_[left+(right-left)*f,Y] for f in fractions],axis=1).astype(np.float32)
ROI=np.array([650,760]);shape=(600,1730)
seed=(seed_full-ROI).reshape(-1,1,2).astype(np.float32)

def register(full):
    g=cv2.cvtColor(cv2.resize(full,None,fx=.5,fy=.5),cv2.COLOR_BGR2GRAY)
    kp,des=sift.detectAndCompute(g,None)
    good=[m for m,n in bf.knnMatch(des0,des,k=2) if m.distance<.70*n.distance]
    src=np.float32([kp[m.trainIdx].pt for m in good]);dst=np.float32([kp0[m.queryIdx].pt for m in good])
    m,inlier=cv2.estimateAffinePartial2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=2,maxIters=4000,confidence=.995)
    assert m is not None and inlier.sum()>12
    pred=cv2.transform(src.reshape(-1,1,2),m).reshape(-1,2)
    residual=np.linalg.norm(pred-dst,axis=1)[inlier.ravel().astype(bool)]*2
    full_m=m.copy();full_m[:,2]*=2
    local_m=full_m.copy();local_m[:,2]-=ROI
    stable=cv2.warpAffine(cv2.cvtColor(full,cv2.COLOR_BGR2GRAY),local_m,shape)
    return stable,dict(matrix_current_to_reference_original_pixels=full_m.tolist(),registration_median_residual_px=float(np.median(residual)),registration_p95_residual_px=float(np.percentile(residual,95)))

if __name__=='__main__':
    initial=cv2.imread(str(OLD/'preview/frame_001s.png'))
    previous=initial[ROI[1]:ROI[1]+shape[1],ROI[0]:ROI[0]+shape[0]]
    previous=cv2.cvtColor(previous,cv2.COLOR_BGR2GRAY)
    cap=cv2.VideoCapture((OLD/'video_path.txt').read_text());points=seed.copy();results=[]
    for second in range(1,208):
        cap.set(cv2.CAP_PROP_POS_MSEC,second*1000);ok,full=cap.read();assert ok
        actual=cap.get(cv2.CAP_PROP_POS_MSEC)/1000
        current,meta=register(full)
        if second>1:
            nxt,ok1,err=cv2.calcOpticalFlowPyrLK(previous,current,points,None,winSize=(17,17),maxLevel=2,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,50,.001))
            back,ok2,_=cv2.calcOpticalFlowPyrLK(current,previous,nxt,None,winSize=(17,17),maxLevel=2,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,50,.001))
            fb=np.linalg.norm(back.reshape(-1,2)-points.reshape(-1,2),axis=1)
            valid=ok1.ravel().astype(bool)&ok2.ravel().astype(bool)&(fb<2)&(err.ravel()<25)
            points=nxt
        else:valid=np.ones(len(points),bool);fb=np.zeros(len(points));err=np.zeros((len(points),1))
        coords=points.reshape(-1,2)+ROI
        results.append(dict(video_s=actual,points_original_camera_px=coords.reshape(78,5,2).tolist(),valid=valid.reshape(78,5).tolist(),fb_px=fb.reshape(78,5).tolist(),**meta))
        if second%20==0:print('side-face tracking',second,'valid',int(valid.sum()),'/',len(valid),flush=True)
        previous=current
    cap.release()
    (ROOT/'side_face_reference.json').write_text(json.dumps(dict(A_user_defined_original_px=[721,830],edge_control_y_left_right_px=edge_control.tolist(),reference_points_full_pixels=seed_full.tolist(),fractions=fractions.tolist(),roi_origin_original_px=ROI.tolist(),roi_size=shape,user_face='red broad left face; narrow right depth face excluded'),indent=2))
    (ROOT/'side_face_sequence.json').write_text(json.dumps(results))
    print('Saved',len(results),'frames',flush=True)
