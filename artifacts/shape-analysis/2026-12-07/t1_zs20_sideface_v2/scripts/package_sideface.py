from pathlib import Path
import csv,json,shutil,zipfile,subprocess,hashlib
import numpy as np
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent
OLD=Path('/workspace/pme_video_t1_zs20_20261207')
OUT=ROOT/'deliverables'
a=json.loads((OUT/'side_face_analysis_v2.json').read_text())
rows=list(csv.DictReader((OUT/'side_face_centerline_v2_PROVISIONAL.csv').open(encoding='utf-8-sig')))
assert len(rows)==1717
for r in rows:
    assert abs(float(r['side_center_x_px'])-(float(r['left_side_edge_x_px'])+float(r['right_side_edge_x_px']))/2)<1e-8
    assert float(r['right_side_edge_x_px'])>float(r['left_side_edge_x_px'])
for i in range(17):
    g=rows[i*101:(i+1)*101]
    assert float(g[0]['side_center_x_px'])==721 and float(g[0]['side_center_z_px'])==830
    assert abs(float(g[-1]['s_initial_mm'])-40)<1e-8
    assert all(np.isfinite(float(r[k])) for r in g for k in r if k not in ['branch','point_source'])
assert len(list((OUT/'overlays').glob('*.png')))==17

fontpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
font=ImageFont.truetype(fontpath,23)
small=ImageFont.truetype(fontpath,20)
im=Image.open(OLD/'preview/frame_001s.png').convert('RGB')
box=(600,710,930,1120);im=im.crop(box).resize((660,820))
d=ImageDraw.Draw(im)
def at(x,y):return ((x-box[0])*2,(y-box[1])*2)
x,y=at(721,830);d.line((x-16,y,x+16,y),fill='#00b050',width=4);d.line((x,y-16,x,y+16),fill='#00b050',width=4)
d.text((x+20,y-35),'修正した点A',font=font,fill='#008030',stroke_width=1)
canvas=Image.new('RGB',(660,940),'white');canvas.paste(im,(0,80));draw=ImageDraw.Draw(canvas)
draw.text((15,10),'高さ：A1 ／ 横位置：A2',font=font,fill='black')
draw.text((15,48),'灰色部品の奥側から試料が出る位置',font=small,fill='black')
draw.text((15,905),'位置指定は画像上の概略。確定した計測精度ではない。',font=small,fill='black')
canvas.save(OUT/'A_position_corrected_v2.png')
shutil.copy2(OLD/'averages_original.csv',OUT/'averages_original.csv')
shutil.copy2(OLD/'deliverables/frame_csv_correspondence_ESTIMATED.csv',OUT/'frame_csv_correspondence_ESTIMATED.csv')
for name in ['segment_side_face.py','track_side_face.py','package_sideface.py']:
    (OUT/'scripts').mkdir(exist_ok=True);shutil.copy2(ROOT/name,OUT/'scripts'/name)
shutil.copy2(OLD/'track_shape.py',OUT/'scripts'/'track_shape.py')

notes=f'''# t＝1 mm・zs＝20 mm：側面中心線の修正版 v2

## 今回の修正
点Aは、ユーザーの「高さ的にはA1、厚み方向的にはA2」に合わせた。基準画像では横721・縦830 pixel付近であり、灰色部品の奥側で試料が出る位置を指定した。旧版の上端位置と換算係数は使わず、黒部40 mmから換算をやり直した。

追う面は、ユーザーが選んだ①の赤枠の広い側面。右側に見える細い奥行き面を含む外形全体の中央ではなく、選択した面の左縁・右縁の中間を中心線候補とした。右縁は、細い奥行き面との境目を意味する。

17点の往復状態について、両縁と中心線を描き直した。赤が左縁、青が右縁、緑が中心線、オレンジが縁を直接使わず補間した区間。点Aと黒部末端Bを黄色で示した。このv2を、以前の中心線候補に代えて確認に使う。

## 抽出方法と確認の範囲
固定された装置の特徴点で画像の並進・回転・倍率を補正した。最初に選択面の幅を画像上で概略指定し、各代表画像の濃淡・両側とのコントラスト・縁の連続性から左右縁の組を探した。その後、曲線を滑らかにして中間を求めた。見かけの幅に対する制約を使っているため、左右縁は独立に精密測定した値ではなく、幅の初期指定にも依存する画像解析の候補である。

17枚の重ね合わせ画像を確認し、中心線の画面上の位置と、補間区間を確認した。弾性はり形状や磁束密度の振幅へ合うよう形状を調整してはいない。一方、画素の真の対応や3次元形状の正しさまで検証したものではない。

各状態は、推定した磁場測定区間の代表画像1枚から抽出している。動画内の30枚を平均した形状ではない。同期合図がないため、「動画時刻＝CSV時刻＋約3.31秒」という旧版の推定対応を引き継いだ。厳密な同時刻測定とは扱わない。

## 座標の読み方
画像右向きをx、下向きをzとする。mm座標の原点は新A。最初の中心線の投影長を40 mmとして、全状態に同じ係数を掛けた。今回の係数は約{a['mm_per_pixel_provisional']:.6f} mm/pixel。これは計測精度ではない。各状態の曲線長を個別に40 mmに揃えてはいない。

s_initial_mmは最初の抽出曲線に沿う位置。101点は画像の対応位置を整理した節点であり、材料上に貼った101個のマーカーを追った値ではない。dx・dzは同じ節点番号の初期形状との差であり、局所ひずみや材料点の厳密な変位としては使わない。

接線角は滑らかな曲線から求めた候補であり、縁の指定や平滑化に敏感である。磁気センサの座標軸への変換はまだ行っていない。

## 残る確認事項
下部の背景目盛りと重なる区間と、縁のコントラストが弱い節点は補間した。各画像の101点中、補間した節点は{min(r['interpolated_nodes'] for r in a['records'])}～{max(r['interpolated_nodes'] for r in a['records'])}点。緑も平滑化後の候補、オレンジは直接読めていない区間である。特にこの区間は最終的な磁場モデルの検証に使う前に輪郭を確認する。

点Aは全状態で同じ支持基準へ指定しているため、点Aが動いていないことから固定部のずれが無いとは結論しない。末端Bは終端位置の補助を使った候補であり、CSVで別のフラグを付けている。

奥行き面を除く修正は行ったが、一方向からの画像なので、透視・レンズ歪み・面の3次元的な傾きは補正しきれていない。独立した縦横のスケール校正も未実施。現在は画像面に投影された側面中心線であり、モデルの真値ではない。

名目変位0～4 mmは操作上のラベル。画像上の黒部末端の移動量をその値へ強制していない。釣り糸は透明10 mm部分の端付近に結ばれているため、黒部Bへ名目変位をそのまま与える力学モデルとは区別する。透明部分・結び目の形状抽出は今回の対象に含めていない。

## ファイル
- A_position_corrected_v2.png：点Aの修正位置。
- side_face_centerlines_17_v2.png：17状態の全体一覧。
- overlays：両縁・中心線を重ねた17枚の拡大可能な画像。
- side_face_centerline_v2_PROVISIONAL.csv：17状態×101点の座標候補、左右縁、初期形状との差、接線角、点の出所。
- side_face_raw_edge_candidates.csv：平滑化前の縁候補とコントラスト、採用・補間の判定。
- averages_original.csv：今回の動画に対応する1回分の磁場測定CSV。3回平均ではない。
- frame_csv_correspondence_ESTIMATED.csv：推定時刻対応。同期済みという意味ではない。
- side_face_analysis_v2.json：設定と各状態の記録。
- scripts：解析に使ったスクリプト。元動画と旧版の解析中間データが別途必要。
'''
(OUT/'README_修正内容.md').write_text(notes,encoding='utf-8')
def esc(s):
    mp={'\\':r'\textbackslash{}','{':r'\{','}':r'\}','%':r'\%','$':r'\$','#':r'\#','&':r'\&','_':r'\_'}
    return ''.join(mp.get(c,c) for c in s)
tex=r'''\documentclass[a4paper]{article}
\usepackage[margin=22mm]{geometry}\usepackage{fontspec}\setmainfont{Noto Sans CJK JP}
\XeTeXlinebreaklocale "ja"\XeTeXlinebreakskip=0pt plus 1pt
\usepackage{graphicx,xurl}\usepackage[unicode]{hyperref}
\setlength{\parindent}{0pt}\setlength{\parskip}{5pt}\setlength{\emergencystretch}{2em}
\begin{document}\fontsize{10}{15}\selectfont
'''
for line in notes.splitlines():
    if line.startswith('# '):tex+=r'\section*{'+esc(line[2:])+'}\n'
    elif line.startswith('## '):tex+=r'\subsection*{'+esc(line[3:])+'}\n'
    elif line.startswith('- '):tex+=r'\noindent\textbullet\ '+esc(line[2:])+r'\par'+'\n'
    elif line:tex+=esc(line)+r'\par'+'\n'
tex+=r'''\clearpage\section*{修正した点A}
\begin{center}\includegraphics[width=.72\textwidth,height=.8\textheight,keepaspectratio]{deliverables/A_position_corrected_v2.png}\end{center}
\clearpage\section*{17状態の中心線候補}
\begin{center}\includegraphics[width=\textwidth,height=.88\textheight,keepaspectratio]{deliverables/side_face_centerlines_17_v2.png}\end{center}
\end{document}'''
(ROOT/'side_face_report.tex').write_text(tex)
p=subprocess.run(['xelatex','-interaction=nonstopmode','-halt-on-error','side_face_report.tex'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
assert p.returncode==0,p.stdout.decode(errors='replace')[-3000:]
shutil.copy2(ROOT/'side_face_report.pdf',OUT/'側面中心線_修正版v2.pdf')
zpath=ROOT/'t1_zs20_sideface_v2.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.rglob('*')):
        if f.is_file():z.write(f,str(f.relative_to(OUT)))
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
print('Validated 17 x 101 points; midpoint, endpoint and finite-value checks passed.')
print(zpath,zpath.stat().st_size,hashlib.sha256(zpath.read_bytes()).hexdigest())
