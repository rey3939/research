from pathlib import Path
import csv,json,shutil,subprocess,zipfile,hashlib
import numpy as np

R=Path(__file__).resolve().parent;OUT=R/'deliverables'
V2=Path('/workspace/pme_video_t1_zs20_sideface_v2_20261207')
a=json.loads((OUT/'analysis_v3.json').read_text())
rows=list(csv.DictReader((OUT/'side_face_centerline_v3_PROVISIONAL.csv').open(encoding='utf-8-sig')))
old=list(csv.DictReader((V2/'deliverables/side_face_centerline_v2_PROVISIONAL.csv').open(encoding='utf-8-sig')))
assert len(rows)==1717
assert len(list((OUT/'overlays').glob('*.png')))==17
assert len(list((OUT/'before_after').glob('*.png')))==17
checks=[]
for i in range(17):
    g=rows[101*i:101*(i+1)];before=old[101*i:101*(i+1)];m=a['records'][i]
    c=np.array([[float(q['side_center_x_px']),float(q['side_center_z_px'])] for q in g])
    l=np.array([[float(q['left_side_edge_x_px']),float(q['left_side_edge_z_px'])] for q in g])
    r=np.array([[float(q['right_side_edge_x_px']),float(q['right_side_edge_z_px'])] for q in g])
    assert np.isfinite(c).all() and np.isfinite(l).all() and np.isfinite(r).all()
    assert np.max(np.abs(c-(l+r)/2))<1e-9
    assert np.all(r[:,0]>l[:,0]) and np.all(np.diff(c[:,1])>0)
    assert np.allclose(c[0],[721,830],rtol=0,atol=1e-9)
    assert np.allclose(c[-1],(np.array(m['B_left_corner_px'])+m['B_right_corner_px'])/2)
    assert abs(float(g[-1]['s_initial_geometry_mm'])-40)<1e-8
    k=m['lower_first_modified_point']
    orig=np.array([[float(q['side_center_x_px']),float(q['side_center_z_px'])] for q in before])
    assert np.max(abs(c[:k]-orig[:k]))<1e-8
    checks.append(dict(record=i+1,node_count=101,upper_pixel_coordinates_retained=True,center_equals_edge_midpoint=True,B_equals_end_corner_midpoint=True))
assert (OUT/'averages_original.csv').read_bytes()==(V2/'deliverables/averages_original.csv').read_bytes()

# Keep time association while removing the obsolete v1 contour-quality columns.
timings=list(csv.DictReader((OUT/'frame_csv_correspondence_ESTIMATED.csv').open(encoding='utf-8-sig')))
fields=list(timings[0])[:12]
with (OUT/'frame_csv_correspondence_ESTIMATED.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fields,extrasaction='ignore');w.writeheader();w.writerows(timings)
shutil.copy2(R/'registration.json',OUT/'image_registration_v3.json')
(OUT/'validation.json').write_text(json.dumps(dict(rows=1717,records=17,magnetic_CSV_bytes_unchanged=True,checks=checks),indent=2))
(OUT/'scripts').mkdir(exist_ok=True)
for name in ['prepare_review.py','correct_lower_face.py','package_v3.py']:
    shutil.copy2(R/name,OUT/'scripts'/name)

notes=f'''# t＝1 mm・zs＝20 mm：オレンジ区間・B点の補正版 v3

## 修正したこと
旧版でオレンジ色だった下部について、17状態すべての代表画像を拡大して確認し、選択した側面の左右縁に手動の指定点を追加した。下部の各縁について、画像の縦座標2000・2075・2150・2225・2300・2340 pixel付近の6点と、黒部と透明部の境界の端点を指定している。指定点の間は、形を保つ区分的3次補間（PCHIP）でつないだ。

補正線は、理論的なはりの形状や、磁場測定値、名目変位へ合わせて作ったものではない。画像上で推定した輪郭に沿う補正である。見えにくい箇所も手動の概略指定を含むため、全画素の縁を直接測定できたという意味ではない。

B点は、黒部と透明部の境界で、選択した側面の左右の端点を別々に指定し、その座標の中点とした。端点の高さが異なる場合も、横・縦の両座標の平均を取っている。側面の右角を中心線の端点として採用しないよう修正した。

点Aと、下部補正区間より上のpixel座標はv2のまま保持した。下部のつなぎ目を含むため、補正範囲は旧オレンジ区間の前後にも及ぶ。黒部40 mmの初期曲線長から一つの換算係数を求め直した。今回の仮換算は約{a['mm_per_pixel_provisional']:.6f} mm/pixelであり、これは測定精度ではない。

## 図の見方
- 紫線：今回、手動の輪郭指定点を使って補正した下部の中心線候補。
- 水色の丸：左右の縁に追加した手動指定点。Bの両側の丸を結ぶ線は黒部と透明部の境界の候補。
- 黄色のB：境界の両端点の中点。
- 赤・青の細線：選択した側面の左右の縁の候補。
- 緑線：上部のv2の中心線候補を引き継いだ部分。精度を保証する色ではない。
- before_after画像：左から、元画像・旧版・下部補正版v3。

## 使うファイル
- side_face_centerline_v3_PROVISIONAL.csv：補正後の17状態×101点。pixel座標、仮換算mm、左右縁、接線角、指定点間の補間かどうかを記録。
- manual_lower_contour_controls.csv：今回追加した手動指定点。再確認・再修正するときの根拠として残した。
- B_points_v3_vs_v2.csv：各状態の境界端点、新B点、旧B点の比較。
- overlays：中心線を試料全体へ重ねた17枚。
- lower_detail：補正した下部の拡大画像17枚。
- before_after：元画像・旧版・補正版の比較17枚。
- lower_review_01_06.pngなど：比較画像をまとめた一覧。
- all_17_centerlines_v3.png：試料全体の17状態一覧。
- averages_original.csv：元の1秒平均磁場データ。数値や行の順序は変更していない。
- frame_csv_correspondence_ESTIMATED.csv：推定した時刻対応。旧版の輪郭追跡の品質列は削除し、時刻と状態の対応だけを残した。
- analysis_v3.json・validation.json：解析条件と出力の整合性確認。
- scripts：作成処理の記録。再実行には元動画・v2の座標などの中間データが別途必要。

## モデルへ入力する前に留意すること
現在の結果は画像面に投影された側面の中心線候補であり、3次元的な断面重心を校正済みの値ではない。弱い輪郭や黒部・透明部の境界には目視指定の幅が残る。サブpixel精度や、誤差が何mm以内という評価は行っていない。

各行のpointは形状を整理するための節点番号。材料上に付けたマーカーを追跡したものではなく、同じ番号の差を局所ひずみとして使わない。s_initial_geometry_mmは初期曲線に沿う幾何学的位置を表す。接線角も補間や端点指定に影響されるため、特にB直前の角度を独立に高精度な測定値として扱わない。

動画とCSVには同期合図がないため、従来の「動画時刻＝CSV時刻＋約3.31秒」という推定対応を引き継いだ。代表画像は各静止状態の1枚であり、1秒間の平均形状ではない。

B点は磁性のある黒部の終端である。実際に糸を結んだ位置は、その先の透明10 mm部分の端付近であり、力学モデルの変位付与点とは区別する。また、点Aを支持基準として固定した処理から、つかみのずれの有無は判定できない。

## 出力で確認したこと
17状態・計1717点の座標に欠損や非有限値がないこと、中心線が左右縁の中点であること、B点が指定した境界端点の中点であること、上部のpixel座標を変えていないこと、元の磁場CSVが変更されていないことを確認した。これらはファイルと計算の整合性確認であり、輪郭位置の計測精度を保証する検証ではない。
'''
(OUT/'README_下部補正v3.md').write_text(notes,encoding='utf-8')
def esc(s):
    mp={'\\':r'\textbackslash{}','{':r'\{','}':r'\}','%':r'\%','$':r'\$','#':r'\#','&':r'\&','_':r'\_'}
    return ''.join(mp.get(c,c) for c in s)
tex=r'''\documentclass[a4paper]{article}
\usepackage[margin=20mm]{geometry}\usepackage{fontspec}\setmainfont{Noto Sans CJK JP}
\XeTeXlinebreaklocale "ja"\XeTeXlinebreakskip=0pt plus 1pt
\usepackage{graphicx,xurl}\usepackage[unicode]{hyperref}
\setlength{\parindent}{0pt}\setlength{\parskip}{4pt}\setlength{\emergencystretch}{2em}
\begin{document}\fontsize{9.5}{14}\selectfont
'''
for line in notes.splitlines():
    if line.startswith('# '):tex+=r'\section*{'+esc(line[2:])+'}\n'
    elif line.startswith('## '):tex+=r'\subsection*{'+esc(line[3:])+'}\n'
    elif line.startswith('- '):tex+=r'\noindent\textbullet\ '+esc(line[2:])+r'\par'+'\n'
    elif line:tex+=esc(line)+r'\par'+'\n'
for filename,title in [
('lower_review_01_06.png','元画像・旧版・補正版：往路0～2.5 mm'),
('lower_review_07_12.png','元画像・旧版・補正版：往路3～4 mm・復路3.5～2.5 mm'),
('lower_review_13_17.png','元画像・旧版・補正版：復路2～0 mm'),
('all_17_centerlines_v3.png','17状態の中心線候補：紫＝下部補正、緑＝上部を保持')]:
    tex+=r'\clearpage\section*{'+esc(title)+'}\n'+r'\begin{center}\includegraphics[width=\textwidth,height=.87\textheight,keepaspectratio]{deliverables/'+filename+r'}\end{center}'+'\n'
tex+=r'\end{document}'
(R/'correction_v3.tex').write_text(tex)
p=subprocess.run(['xelatex','-interaction=nonstopmode','-halt-on-error','correction_v3.tex'],cwd=R,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
assert p.returncode==0,p.stdout.decode(errors='replace')[-3000:]
shutil.copy2(R/'correction_v3.pdf',OUT/'オレンジ区間・B点_補正版v3.pdf')
zpath=R/'t1_zs20_lower_corrected_v3.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(OUT.rglob('*')):
        if f.is_file():z.write(f,str(f.relative_to(OUT)))
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
print('17 states / 1717 nodes validated; original magnetic data unchanged.')
print('ZIP',zpath.stat().st_size,'SHA256',hashlib.sha256(zpath.read_bytes()).hexdigest())
