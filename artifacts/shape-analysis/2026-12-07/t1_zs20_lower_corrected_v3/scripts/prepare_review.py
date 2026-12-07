from pathlib import Path
import sys,json,csv,cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent
V2=Path('/workspace/pme_video_t1_zs20_sideface_v2_20261207')
OLD=Path('/workspace/pme_video_t1_zs20_20261207')
sys.path.insert(0,str(V2))
from track_side_face import register,ROI
(R/'frames').mkdir(exist_ok=True)
(R/'review').mkdir(exist_ok=True)
a=json.loads((V2/'deliverables/side_face_analysis_v2.json').read_text())
rows=list(csv.DictReader((V2/'deliverables/side_face_centerline_v2_PROVISIONAL.csv').open(encoding='utf-8-sig')))
cap=cv2.VideoCapture((OLD/'video_path.txt').read_text())
tiles=[];regs=[]
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
for i,r in enumerate(a['records']):
    cap.set(cv2.CAP_PROP_POS_MSEC,1000*r['video_s']);ok,full=cap.read();assert ok
    gray,reg=register(full);cv2.imwrite(str(R/'frames'/f'{i+1:02d}.png'),gray);regs.append(reg)
    g=[q for q in rows if int(q['record'])==i+1 and float(q['side_center_z_px'])>=1950]
    xs=[float(q['side_center_x_px']) for q in g]
    x0=int(np.floor((min(xs)-45)/10)*10);x1=x0+200;y0=1950;y1=2430
    crop=Image.fromarray(gray).crop((x0-ROI[0],y0-ROI[1],x1-ROI[0],y1-ROI[1])).convert('RGB').resize((400,960))
    t=Image.new('RGB',(480,1040),'white');t.paste(crop,(35,70));d=ImageDraw.Draw(t)
    d.text((10,5),f'{i+1:02d} {r["branch"]} {r["nominal_tip_displacement_mm"]:g}mm',font=font,fill='black')
    for x in range(x0,x1+1,10):
        xx=35+(x-x0)*2;d.text((xx-9,28),str(x),font=font,fill='blue');d.line((xx,51,xx,70),fill='blue')
    for y in range(y0,y1+1,25):
        yy=70+(y-y0)*2;d.text((438,yy-6),str(y),font=font,fill='red');d.line((430,yy,437,yy),fill='red')
    t.save(R/'review'/f'{i+1:02d}_clean.png');tiles.append(t)
cap.release()
(R/'registration.json').write_text(json.dumps(regs,indent=2))
for j in range(0,17,2):
    im=Image.new('RGB',(960,1040),'#ddd')
    for k,t in enumerate(tiles[j:j+2]):im.paste(t,(480*k,0))
    im.save(R/'review'/f'pair_{j+1:02d}_{min(j+2,17):02d}.png')
print('Prepared 17 apparatus crops and 9 inspection sheets.')
