from pathlib import Path
import csv,json,shutil,cv2,numpy as np
from scipy.interpolate import PchipInterpolator
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent
V2=Path('/workspace/pme_video_t1_zs20_sideface_v2_20261207')
OUT=ROOT/'deliverables';OUT.mkdir(exist_ok=True)
for q in ['overlays','lower_detail','before_after']:(OUT/q).mkdir(exist_ok=True)
a=json.loads((V2/'deliverables/side_face_analysis_v2.json').read_text())
old=list(csv.DictReader((V2/'deliverables/side_face_centerline_v2_PROVISIONAL.csv').open(encoding='utf-8-sig')))
ROI=np.array([650.,760.]);A=np.array([721.,830.])
# Visual digitisation in the stabilised original-resolution review images.
# Rows: x coordinates of left edge / selected side-face crease at
# y=2000,2075,2150,2225,2300,2340 px, then the two black/clear junction corners.
# These are manually estimated image contours, not an elasticity or displacement fit.
# The visible crease is weak at several locations: no subpixel accuracy is asserted.
Y=np.array([2000.,2075.,2150.,2225.,2300.,2340.])
controls=[
([734,735,739,741,739,739],[768,768,772,774,770,766],[728,2369],[761,2368]),
([750,752,758,762,767,765],[783,785,792,796,800,797],[754,2369],[791,2367]),
([767,771,776,781,789,794],[801,806,811,815,824,827],[787,2368],[822,2365]),
([780,788,797,807,817,820],[813,821,831,840,851,851],[812,2366],[847,2363]),
([791,801,812,824,837,840],[826,836,845,855,871,873],[834,2364],[868,2362]),
([803,815,827,839,853,856],[836,848,860,873,887,890],[850,2363],[887,2360]),
([817,829,844,858,875,878],[850,864,878,893,910,913],[872,2365],[909,2361]),
([831,845,860,875,891,894],[864,878,893,908,924,930],[888,2362],[925,2358]),
([841,858,876,892,914,917],[874,891,909,927,947,951],[916,2359],[951,2352]),
([824,838,852,866,887,892],[858,872,886,901,919,924],[887,2364],[924,2359]),
([816,828,842,856,873,876],[849,862,876,890,906,909],[870,2362],[906,2358]),
([803,815,827,840,853,855],[837,849,861,874,887,890],[850,2365],[887,2360]),
([790,800,810,821,831,833],[824,834,844,855,866,867],[826,2366],[861,2361]),
([780,787,795,804,814,818],[813,821,829,837,848,850],[811,2369],[846,2365]),
([766,772,778,784,792,795],[800,806,812,818,826,828],[788,2369],[823,2367]),
([751,754,758,764,771,767],[785,787,792,797,803,801],[757,2368],[792,2366]),
([734,736,741,741,740,738],[768,769,774,775,772,768],[728,2368],[763,2365]),
]
font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',21)
small=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',17)
results=[];controlrows=[];tiles=[];comparisons=[]
for i,(lx,rx,lb,rb) in enumerate(controls):
    g=[r for r in old if int(r['record'])==i+1]
    original_left=np.array([[float(r['left_side_edge_x_px']),float(r['left_side_edge_z_px'])] for r in g])
    original_right=np.array([[float(r['right_side_edge_x_px']),float(r['right_side_edge_z_px'])] for r in g])
    original_center=(original_left+original_right)/2
    # Keep the upper part as supplied in v2. Extend each lower contour to its own
    # junction corner; this permits an inclined black/clear end face.
    j0=np.flatnonzero(original_center[:,1]<1950)[-1]
    leftanchors=np.vstack([original_left[j0],np.c_[lx,Y],lb])
    rightanchors=np.vstack([original_right[j0],np.c_[rx,Y],rb])
    leftfun=PchipInterpolator(leftanchors[:,1],leftanchors[:,0])
    rightfun=PchipInterpolator(rightanchors[:,1],rightanchors[:,0])
    left=original_left.copy();right=original_right.copy()
    u=(original_center[j0:,1]-original_center[j0,1])/(original_center[-1,1]-original_center[j0,1])
    zl=original_left[j0,1]+u*(lb[1]-original_left[j0,1])
    zr=original_right[j0,1]+u*(rb[1]-original_right[j0,1])
    left[j0:]=np.c_[leftfun(zl),zl];right[j0:]=np.c_[rightfun(zr),zr]
    left[-1]=lb;right[-1]=rb
    center=(left+right)/2
    ds=np.r_[0,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))]
    theta=np.degrees(np.arctan2(np.gradient(center[:,0],ds),np.gradient(center[:,1],ds)))
    gray=cv2.imread(str(ROOT/'frames'/f'{i+1:02d}.png'),0)
    im=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    def poly(arr,color,width):
        cv2.polylines(im,[np.rint(arr-ROI).astype(np.int32)],False,color,width,cv2.LINE_AA)
    poly(left,(0,0,230),1);poly(right,(230,90,0),1)
    # Green: retained upper estimate. Magenta: revised manually guided lower estimate.
    poly(center[:j0+1],(0,215,0),2);poly(center[j0:],(200,0,200),2)
    for arr in [leftanchors[1:],rightanchors[1:]]:
        for q in arr:cv2.circle(im,tuple(np.rint(q-ROI).astype(int)),3,(255,255,0),1,cv2.LINE_AA)
    for label,q,col in [('A',center[0],(0,255,255)),('B',center[-1],(0,255,255))]:
        p=tuple(np.rint(q-ROI).astype(int));cv2.circle(im,p,5,col,1,cv2.LINE_AA)
        cv2.putText(im,label,(p[0]+8,p[1]+14),cv2.FONT_HERSHEY_SIMPLEX,.55,col,1,cv2.LINE_AA)
    p1,p2=[tuple(np.rint(np.array(p)-ROI).astype(int)) for p in [lb,rb]]
    cv2.line(im,p1,p2,(255,255,0),1,cv2.LINE_AA)
    meta=a['records'][i];stem=f'{i+1:02d}_{meta["branch"]}_{meta["nominal_tip_displacement_mm"]:g}mm'
    cv2.imwrite(str(OUT/'overlays'/(stem+'.png')),im)
    x0=int(np.floor((min(leftanchors[:,0])-35)/10)*10)
    x1=int(np.ceil((max(rightanchors[:,0])+45)/10)*10)
    box=(x0-int(ROI[0]),1950-int(ROI[1]),x1-int(ROI[0]),2430-int(ROI[1]))
    new=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)).crop(box)
    oldim=Image.open(V2/'deliverables/overlays'/(stem+'.png')).crop(box)
    clean=Image.fromarray(gray).convert('RGB').crop(box)
    detail=Image.new('RGB',(new.width*3,540),'white')
    for k,(src,title) in enumerate([(clean,'元画像'),(oldim,'旧版'),(new,'下部補正版 v3')]):
        detail.paste(src,(k*new.width,45));d=ImageDraw.Draw(detail);d.text((k*new.width+8,8),title,font=small,fill='black')
    detail.save(OUT/'before_after'/(stem+'.png'))
    new.resize((new.width*2,new.height*2)).save(OUT/'lower_detail'/(stem+'.png'))
    tile=Image.new('RGB',(245,660),'white');thumb=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB));thumb.thumbnail((220,605));tile.paste(thumb,(12,48))
    d=ImageDraw.Draw(tile);d.text((8,5),f'{i+1:02d} {meta["branch"]} {meta["nominal_tip_displacement_mm"]:g} mm',font=small,fill='black');d.text((8,28),'紫：下部補正 ／ 水色：指定点',font=small,fill='black');tiles.append(tile)
    for side,arr in [('left',leftanchors[1:]),('right',rightanchors[1:])]:
        for k,q in enumerate(arr):controlrows.append([i+1,side,k,float(q[0]),float(q[1]),'black_clear_corner' if k==len(arr)-1 else 'visual_contour_guide','manual_visual_estimate_not_subpixel'])
    results.append(dict(left=left,right=right,center=center,theta=theta,j0=int(j0),lb=lb,rb=rb,oldcenter=original_center,leftanchors=leftanchors,rightanchors=rightanchors))

mm=40/np.linalg.norm(np.diff(results[0]['center'],axis=0),axis=1).sum()
initial_arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(results[0]['center'],axis=0),axis=1))]*mm
with (OUT/'side_face_centerline_v3_PROVISIONAL.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['record','nominal_tip_displacement_mm','branch','video_frame_s','point','s_initial_geometry_mm','left_side_edge_x_px','left_side_edge_z_px','right_side_edge_x_px','right_side_edge_z_px','side_center_x_px','side_center_z_px','side_center_x_mm_provisional','side_center_z_mm_provisional','dx_same_geometry_index_mm_provisional','dz_same_geometry_index_mm_provisional','tangent_angle_deg_from_down','point_source'])
    for i,r in enumerate(results):
        meta=a['records'][i]
        original_group=[q for q in old if int(q['record'])==i+1]
        for j,q in enumerate(r['center']):
            source='A_user_defined_support_reference' if j==0 else 'B_midpoint_of_manually_estimated_black_clear_corners' if j==100 else 'manual_contour_guides_PCHIP_interpolation' if j>r['j0'] else 'retained_v2_'+original_group[j]['point_source']
            d=(q-results[0]['center'][j])*mm
            w.writerow([i+1,meta['nominal_tip_displacement_mm'],meta['branch'],meta['video_s'],j,initial_arc[j],*r['left'][j],*r['right'][j],*q,*((q-A)*mm),*d,r['theta'][j],source])
with (OUT/'manual_lower_contour_controls.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['record','side','control','x_reference_px','z_reference_px','role','precision_status']);w.writerows(controlrows)
with (OUT/'B_points_v3_vs_v2.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['record','nominal_tip_displacement_mm','branch','left_corner_x_px','left_corner_z_px','right_corner_x_px','right_corner_z_px','B_v3_x_px','B_v3_z_px','B_v2_x_px','B_v2_z_px','change_px'])
    for i,r in enumerate(results):
        meta=a['records'][i];w.writerow([i+1,meta['nominal_tip_displacement_mm'],meta['branch'],*r['lb'],*r['rb'],*r['center'][-1],*r['oldcenter'][-1],float(np.linalg.norm(r['center'][-1]-r['oldcenter'][-1]))])
sheet=Image.new('RGB',(245*6,660*3),'#ddd')
for i,t in enumerate(tiles):sheet.paste(t,((i%6)*245,(i//6)*660))
sheet.save(OUT/'all_17_centerlines_v3.png')
shutil.copy2(V2/'deliverables/averages_original.csv',OUT/'averages_original.csv')
shutil.copy2(V2/'deliverables/frame_csv_correspondence_ESTIMATED.csv',OUT/'frame_csv_correspondence_ESTIMATED.csv')
report=dict(version=3,scope='manual contour-guided correction of lower region including former orange interval; upper v2 estimates retained',A_reference_px=A.tolist(),mm_per_pixel_provisional=float(mm),black_length_for_single_initial_scale_mm=40,center_definition='midpoint of selected side-face boundaries; endpoint B midpoint of separate black-clear junction corner estimates',method='Visual manual contour guide estimates at six image heights plus two endpoint corners; PCHIP between guides; no mechanical model, nominal displacement or magnetic output fitting',guide_precision='approximate visual digitization; no subpixel accuracy or calibrated uncertainty claimed',old_time_offset_s=a['time_offset_s'],synchronization_status='no cue; estimated association retained',coordinates_status='2D projected side-face geometry, not calibrated 3D centroid positions',point_correspondence='geometric node correspondence only, not material-point tracking',records=[dict(record=i+1,video_s=a['records'][i]['video_s'],nominal_tip_displacement_mm=a['records'][i]['nominal_tip_displacement_mm'],lower_first_modified_point=r['j0']+1,B_left_corner_px=r['lb'],B_right_corner_px=r['rb'],B_center_px=r['center'][-1].tolist(),B_change_from_v2_px=float(np.linalg.norm(r['center'][-1]-r['oldcenter'][-1]))) for i,r in enumerate(results)])
(OUT/'analysis_v3.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('Exported 17 manually guided lower corrections, 1717 centerline nodes; scale',mm)
