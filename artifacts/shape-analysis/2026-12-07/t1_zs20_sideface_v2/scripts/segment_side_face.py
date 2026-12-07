from pathlib import Path
import sys,json,csv,cv2,numpy as np
from scipy.interpolate import PchipInterpolator,UnivariateSpline
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent;OLD=Path('/workspace/pme_video_t1_zs20_20261207')
sys.path.insert(0,str(ROOT))
from track_side_face import register,ROI,edge_control
OUT=ROOT/'deliverables';OUT.mkdir(exist_ok=True);(OUT/'overlays').mkdir(exist_ok=True)
prior=list(csv.DictReader((OLD/'deliverables/centerline_candidates_PROVISIONAL.csv').open(encoding='utf-8-sig')))
oldmeta=json.loads((OLD/'deliverables/analysis_record.json').read_text())
groups=[[r for r in prior if int(r['record'])==i+1] for i in range(17)]
origin=np.array([721.,830.]);ys0=np.linspace(830,2370,101)
initial=np.array([[float(r['x_ref_camera_px']),float(r['z_ref_camera_px'])] for r in groups[0]])
facewidth=PchipInterpolator(edge_control[:,0],edge_control[:,2]-edge_control[:,1])(ys0)
reference_center=PchipInterpolator(edge_control[:,0],(edge_control[:,1]+edge_control[:,2])/2)(ys0)
reference_s=np.r_[0,np.cumsum(np.hypot(np.diff(reference_center),np.diff(ys0)))]
offsets=np.arange(-35,36);profile_x=np.arange(-90,91)
cap=cv2.VideoCapture((OLD/'video_path.txt').read_text())
results=[];tiles=[];raw_rows=[]
for record,g in enumerate(groups):
    nominal=oldmeta['records'][record]['nominal_tip_displacement_mm'];branch=oldmeta['records'][record]['branch']
    sec=oldmeta['records'][record]['representative_frame_video_s'];cap.set(cv2.CAP_PROP_POS_MSEC,sec*1000);ok,full=cap.read();assert ok
    image,registration=register(full)
    oldxy=np.array([[float(r['x_ref_camera_px']),float(r['z_ref_camera_px'])] for r in g])
    # The old curve is only a broad image search corridor, not the new measured centerline.
    xy=np.c_[np.interp(ys0,initial[:,1],oldxy[:,0]),np.interp(ys0,initial[:,1],oldxy[:,1])]
    slope=np.gradient(xy[:,0],xy[:,1]);cost=np.empty((101,71));best_width=np.empty_like(cost)
    quality=np.empty_like(cost);contrasts=np.empty_like(cost)
    for j,q in enumerate(xy):
        yy=np.arange(-8,9,dtype=np.float32)
        mapx=(q[0]-ROI[0]+profile_x[None,:]+slope[j]*yy[:,None]).astype(np.float32)
        mapy=np.broadcast_to((q[1]-ROI[1]+yy[:,None]),mapx.shape).astype(np.float32)
        samples=cv2.remap(image,mapx,mapy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        profile=np.median(samples,axis=0).astype(float)
        profile=cv2.GaussianBlur(profile.reshape(1,-1),(5,1),.8).ravel()
        target=facewidth[j]
        for k,offset in enumerate(offsets):
            center=90+offset;best=None
            for w in np.unique(np.rint(target*np.array([.85,.925,1,1.075,1.15])).astype(int)):
                half=w/2;l=int(np.floor(center-half));r=int(np.ceil(center+half))
                inside=profile[l:r+1];left=profile[l-7:l-1];right=profile[r+2:r+8]
                mu=inside.mean();sd=inside.std();cl=left.mean()-mu;cr=right.mean()-mu
                # The selected broad side is the dark face. Width is initialized from that face,
                # so a broad outer silhouette including the bright depth face is not rewarded.
                c=mu+.15*sd-.4*cl-.4*cr+.10*(w-target)**2
                if best is None or c<best[0]:best=(c,w,mu,min(cl,cr))
            cost[j,k]=best[0];best_width[j,k]=best[1];quality[j,k]=best[2];contrasts[j,k]=best[3]
    # Image-path continuity only: no elastic beam shape, tip displacement or magnetic output is fitted.
    dp=cost[0].copy();parents=[]
    for j in range(1,101):
        transition=dp[:,None]+.18*(offsets[:,None]-offsets[None,:])**2
        parent=transition.argmin(axis=0);dp=cost[j]+transition[parent,np.arange(71)];parents.append(parent)
    path=[int(dp.argmin())]
    for parent in parents[::-1]:path.append(int(parent[path[-1]]))
    path=path[::-1];ind=np.arange(101)
    center_x=xy[:,0]+offsets[path];width=best_width[ind,path]
    left_x=center_x-width/2;right_x=center_x+width/2
    accepted=(contrasts[ind,path]>2)&(quality[ind,path]<112)
    # Geometry at the clamp outlet is user specified; do not infer support slip from this anchor.
    center_x[0]=origin[0];xy[0,1]=origin[1];left_x[0]=origin[0]-facewidth[0]/2;right_x[0]=origin[0]+facewidth[0]/2
    accepted[0]=True
    # Keep the ruler overlap explicit, rather than disguising a weakly resolved edge as a measurement.
    ruler=(ys0>=2080)&(ys0<=2320)
    use=accepted&~ruler;use[-1]=True
    assert use.sum()>50,(record,use.sum())
    weights=np.ones(use.sum());ii=np.flatnonzero(use);weights[ii==0]=20;weights[ii==100]=10
    L=UnivariateSpline(reference_s[use],left_x[use],w=weights,s=use.sum()*1.5**2,k=3)
    R=UnivariateSpline(reference_s[use],right_x[use],w=weights,s=use.sum()*1.5**2,k=3)
    Z=UnivariateSpline(reference_s[use],xy[use,1],w=weights,s=use.sum()*1.5**2,k=3)
    l=np.c_[L(reference_s),Z(reference_s)];r=np.c_[R(reference_s),Z(reference_s)]
    l[0]=origin+[-facewidth[0]/2,0];r[0]=origin+[facewidth[0]/2,0]
    c=(l+r)/2
    color=cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
    for edge,col in [(l,(0,0,255)),(r,(255,100,0))]:cv2.polylines(color,[np.rint(edge-ROI).astype(int)],False,col,1)
    for j in range(100):cv2.line(color,tuple(np.rint(c[j]-ROI).astype(int)),tuple(np.rint(c[j+1]-ROI).astype(int)),(0,180,255) if not(use[j] and use[j+1]) else (0,240,0),2)
    for name,q in [('A',c[0]),('B',c[-1])]:
        pt=tuple(np.rint(q-ROI).astype(int));cv2.circle(color,pt,7,(0,255,255),2);cv2.putText(color,name,(pt[0]+12,pt[1]-5),cv2.FONT_HERSHEY_SIMPLEX,.6,(0,255,255),2)
    stem=f'{record+1:02d}_{branch}_{nominal:g}mm';cv2.imwrite(str(OUT/'overlays'/(stem+'.png')),color)
    tile=Image.new('RGB',(230,655),'white');im=Image.fromarray(cv2.cvtColor(color,cv2.COLOR_BGR2RGB));im.thumbnail((210,605));tile.paste(im,(10,40));d=ImageDraw.Draw(tile);d.text((5,5),f'{record+1:02d} {branch} {nominal:g} mm',fill='black');d.text((5,22),'red/blue: side; green: midpoint',fill='black');tiles.append(tile)
    theta=np.degrees(np.arctan2((L.derivative()(reference_s)+R.derivative()(reference_s))/2,Z.derivative()(reference_s)))
    results.append(dict(center=c,left=l,right=r,theta=theta,used=use,raw_center=np.c_[center_x,xy[:,1]],raw_left=left_x,raw_right=right_x,width=width,accepted=accepted,ruler=ruler,nominal=nominal,branch=branch,video_s=sec,registration=registration))
    for j in range(101):raw_rows.append([record+1,j,ys0[j],left_x[j],right_x[j],center_x[j],xy[j,1],width[j],contrasts[j,path[j]],quality[j,path[j]],int(accepted[j]),int(ruler[j]),int(use[j])])
    print('segmented',record+1,'used',int(use.sum()),'median width',float(np.median(width)),flush=True)
cap.release()
mm=40/np.linalg.norm(np.diff(results[0]['center'],axis=0),axis=1).sum()
initial_arc_mm=np.r_[0,np.cumsum(np.linalg.norm(np.diff(results[0]['center'],axis=0),axis=1))]*mm
with (OUT/'side_face_centerline_v2_PROVISIONAL.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['record','nominal_tip_displacement_mm','branch','video_frame_s','point','s_initial_mm','left_side_edge_x_px','left_side_edge_z_px','right_side_edge_x_px','right_side_edge_z_px','side_center_x_px','side_center_z_px','side_center_x_mm_provisional','side_center_z_mm_provisional','dx_from_initial_mm_provisional','dz_from_initial_mm_provisional','tangent_angle_deg_from_down','point_source'])
    for i,c in enumerate(results):
        for j in range(101):
            p=c['center'][j];q=(p-results[0]['center'][j])*mm
            state='user_defined_A_anchor' if j==0 else 'assisted_black_endpoint_candidate' if j==100 else 'interpolated_ruler_or_weak_edge' if not c['used'][j] else 'midpoint_of_smoothed_side_face_edge_candidates'
            w.writerow([i+1,c['nominal'],c['branch'],c['video_s'],j,initial_arc_mm[j],*c['left'][j],*c['right'][j],*p,*((p-origin)*mm),*q,c['theta'][j],state])
with (OUT/'side_face_raw_edge_candidates.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['record','point','initial_reference_z_px','left_side_edge_x_px','right_side_edge_x_px','side_center_x_px','side_center_z_px','side_width_px','minimum_local_contrast','face_mean_gray','accepted_contrast','ruler_overlap','used_in_smoothing']);w.writerows(raw_rows)
sheet=Image.new('RGB',(230*6,655*3),'#ddd')
for i,t in enumerate(tiles):sheet.paste(t,((i%6)*230,(i//6)*655))
sheet.save(OUT/'side_face_centerlines_17_v2.png')
report=dict(version=2,A_reference_camera_px=origin.tolist(),A_user_instruction='高さ的にはA1だけど，厚み方向的にはA2が近い',target_face='User-selected red broad left face. Narrow right visible depth face excluded.',black_length_mm=40,transparent_length_mm=10,mm_per_pixel_provisional=float(mm),center_definition='(left side-face edge + right side-face edge) / 2 in the image plane; not outer silhouette midpoint',method='Manual initial face-width seeds; local intensity/contrast edge-pair search with width regularization and image-path continuity; spline smoothing. No beam model or magnetic amplitude fitted.',edge_control_y_left_right_px=edge_control.tolist(),old_curve_role='Only a broad search corridor and temporal correspondence. Not used as corrected coordinates.',A_anchor_fixed_as_support_reference=True,support_slip_not_evaluated_from_A_anchor=True,full_3D_perspective_reconstruction_performed=False,mm_scale_status='single initial 40mm scale; independent perspective and two-axis calibration not performed',time_offset_s=oldmeta['estimated_offset_s'],time_matching='Retains estimated hold correspondence from v1, no synchronization cue',records=[dict(record=i+1,nominal_tip_displacement_mm=c['nominal'],branch=c['branch'],video_s=c['video_s'],accepted_edge_nodes=int(c['used'].sum()),interpolated_nodes=int((~c['used']).sum()),median_projected_side_width_px=float(np.median(c['width'])),black_end_dx_mm_provisional=float((c['center'][-1,0]-results[0]['center'][-1,0])*mm)) for i,c in enumerate(results)])
(OUT/'side_face_analysis_v2.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('new scale',mm,flush=True)
