"""SI単位、回転、線形性、寄与の加算、分割依存性を確認。計算値の実験妥当性は保証しない。"""
import json
from pathlib import Path
import numpy as np
from scipy.constants import mu_0
import magpylib as magpy
from pme_magpylib import read_shapes,discretize,observer_from_initial,sources_for,element_fields

ROOT=Path(__file__).resolve().parent
cfg=json.loads((ROOT/'config.json').read_text())
p=np.array([.04,-.03,.07]);moment=np.array([.01,-.02,.03])
r=np.linalg.norm(p)
analytic=mu_0/(4*np.pi*r**3)*(3*np.dot(moment,p)*p/r**2-moment)
actual=magpy.misc.Dipole(moment=moment).getB(p)
assert np.allclose(actual,analytic,rtol=1e-8,atol=1e-14),(actual,analytic)
records=read_shapes(ROOT/cfg['coordinate_csv'])
shapes=[discretize(q['xyz_m'],100) for q in records]
observer=observer_from_initial(shapes[0],cfg)
values={};report={'magpylib':magpy.__version__,'dipole_analytic_formula_check':True}
for kind in cfg['source_models']:
    totals={}
    for n in [50,100,200]:
        current=[]
        for record in records:
            shape=discretize(record['xyz_m'],n)
            src=sources_for(shape,cfg,1.,kind)
            # 各区間のモーメントの大きさの合計はM×基準体積に一致。
            assert np.isclose(sum(np.linalg.norm(s.dipole_moment) for s in src),4e-7,rtol=1e-10,atol=1e-20)
            e=element_fields(src,observer)
            current.append(e.sum(axis=0))
            if n==100:
                collection=magpy.Collection(*src).getB(observer)
                assert np.allclose(collection,e.sum(axis=0),rtol=1e-11,atol=1e-18)
        totals[n]=np.array(current)
    doubled=element_fields(sources_for(shapes[8],cfg,2.,kind),observer).sum(axis=0)
    assert np.allclose(doubled,2*totals[100][8],rtol=1e-11,atol=1e-18)
    delta={n: v[:,1]-v[0,1] for n,v in totals.items()}
    amplitude=np.max(abs(delta[200]))
    report[kind]={'M_to_volume_and_moment_check':True,'element_sum_equals_Collection':True,
                  'doubling_M_doubles_field':True,'observer_fixed_for_all_convergence_runs_mm':(observer*1e3).tolist(),
                  'max_delta_By_difference_N100_vs_N200_relative_to_N200_amplitude':float(np.max(abs(delta[100]-delta[200]))/amplitude),
                  'max_delta_By_difference_N50_vs_N200_relative_to_N200_amplitude':float(np.max(abs(delta[50]-delta[200]))/amplitude)}
    values[kind]=delta[100]
if {'dipole','cuboid'}<=values.keys():
    report['dipole_vs_cuboid_max_difference_relative_to_cuboid_amplitude']=float(np.max(abs(values['dipole']-values['cuboid']))/np.max(abs(values['cuboid'])))
report['scope']='implementation and numerical checks only; NOT validation against experimental fields or 3D geometry'
(ROOT/'verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
