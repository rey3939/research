# -*- coding: utf-8 -*-
"""PMEの画像中心線からMagpylib 5で磁場を求める。

同じフォルダのconfig.jsonを編集し、このファイルを実行する。
Spyder: runfile(...)。端末: python pme_magpylib.py
Magpylib 5: 長さm、磁化A/m、磁気モーメントA m^2、磁束密度T。
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "pme_magpylib_mpl"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "pme_magpylib_cache"))
import numpy as np
import magpylib as magpy
from scipy.spatial.transform import Rotation
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent


def read_shapes(path):
    """画像右向き→モデルY、下向き→モデルZ、モデルXは幅（画面奥行き）。"""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("座標CSVが空です。")
    records = []
    for key in sorted({int(r["record"]) for r in rows}):
        group = sorted((r for r in rows if int(r["record"]) == key), key=lambda r: int(r["point"]))
        xyz_mm = np.array([[0, float(r["side_center_x_mm_provisional"]),
                            float(r["side_center_z_mm_provisional"])] for r in group])
        if not np.isfinite(xyz_mm).all() or np.any(np.diff(xyz_mm[:, 2]) <= 0):
            raise ValueError(f"record {key}: 欠損、非有限値、またはZ方向に折り返す曲線があります。")
        records.append(dict(record=key, displacement_mm=float(group[0]["nominal_tip_displacement_mm"]),
                            branch=group[0]["branch"], video_s=float(group[0]["video_frame_s"]),
                            xyz_m=xyz_mm * 1e-3))
    return records


def discretize(xyz_m, n):
    """各形状を等しい正規化弧長で区切る。材料点の追跡ではない。"""
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xyz_m, axis=0), axis=1))]
    if np.any(np.diff(arc) <= 0):
        raise ValueError("重複点があり弧長が増加しません。")
    edges_s = np.linspace(0, arc[-1], n + 1)
    nodes = np.column_stack([np.interp(edges_s, arc, xyz_m[:, j]) for j in range(3)])
    delta = np.diff(nodes, axis=0)
    tangent = delta / np.linalg.norm(delta, axis=1)[:, None]
    # 平面内で接線と直交する厚み方向。初期の直線なら+Y。
    normal = np.column_stack([np.zeros(n), tangent[:, 2], -tangent[:, 1]])
    return dict(nodes=nodes, centers=(nodes[:-1] + nodes[1:]) / 2,
                tangent=tangent, normal=normal, projected_length_m=float(arc[-1]))


def observer_from_initial(initial, config):
    """初期側面から水平（モデルY方向）10mm等。以降は観測点を固定。"""
    explicit = config.get("observer_position_model_mm")
    if explicit is not None:
        p = np.asarray(explicit, dtype=float)
        if p.shape != (3,) or not np.isfinite(p).all():
            raise ValueError("observer_position_model_mmは有限な[X,Y,Z]を指定します。")
        return p * 1e-3
    side = config["sensor_side_image"]
    if side not in [-1, 1]:
        raise ValueError("sensor_side_imageは画像左=-1、右=+1です。")
    z_s = config["sensor_z_mm"] * 1e-3
    xyz = initial["nodes"]
    t = np.gradient(xyz, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    normal = np.column_stack([np.zeros(len(t)), t[:, 2], -t[:, 1]])
    # 初期中心線から厚みの半分だけ法線方向へずらし、側面を近似。
    surface = xyz + side * normal * config["thickness_mm"] * 0.5e-3
    if np.any(np.diff(surface[:, 2]) <= 0) or not surface[0, 2] <= z_s <= surface[-1, 2]:
        raise ValueError("初期側面と指定Zの交点が求まりません。観測点座標を直接指定してください。")
    y_surface = np.interp(z_s, surface[:, 2], surface[:, 1])
    return np.array([config["sensor_width_offset_mm"] * 1e-3,
                     y_surface + side * config["surface_gap_mm"] * 1e-3, z_s])


def sources_for(shape, cfg, magnetization_Apm, kind):
    n = len(shape["centers"])
    width = cfg["width_mm"] * 1e-3
    thick = cfg["thickness_mm"] * 1e-3
    # 投影長の見かけの変化で磁性体総量が変わらないようにする。
    # 長手方向の伸びを無視する仮定のもと、各区間に等しい基準体積を割り当てる。
    ds_ref = cfg["magnetic_free_length_mm"] * 1e-3 / n
    volume = width * thick * ds_ref
    sign = cfg["magnetization_normal_sign"]
    if sign not in [-1, 1]:
        raise ValueError("magnetization_normal_signは+1または-1です。")
    objects = []
    for p, tangent, normal in zip(shape["centers"], shape["tangent"], shape["normal"]):
        if kind == "dipole":
            objects.append(magpy.misc.Dipole(position=p, moment=sign * magnetization_Apm * volume * normal))
        elif kind == "cuboid":
            # 局所X=幅、局所Y=厚み、局所Z=長さ。列が各局所軸の全体座標。
            rotation = Rotation.from_matrix(np.column_stack(([1., 0, 0], normal, tangent)))
            objects.append(magpy.magnet.Cuboid(position=p, orientation=rotation,
                           dimension=(width, thick, ds_ref), magnetization=(0, sign * magnetization_Apm, 0)))
        else:
            raise ValueError(f"未知のsource model: {kind}")
    return objects


def element_fields(sources, observer):
    # 合計前の符号付きベクトルを保存する。大きさを先に足さない。
    return np.array([src.getB(observer) for src in sources], dtype=float)


def save_csv(path, fields, rows):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)


def run(config_path):
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if cfg.get("width_mm") is None or cfg["width_mm"] <= 0 or cfg["thickness_mm"] <= 0:
        raise ValueError("width_mmとthickness_mmを正のmm値にしてください。")
    if cfg["surface_gap_mm"] < 0 or cfg["magnetic_free_length_mm"] <= 0:
        raise ValueError("距離・自由長を確認してください。")
    n = cfg["n_segments"]
    if not isinstance(n, int) or n < 2:
        raise ValueError("n_segmentsは2以上の整数です。")
    M = cfg.get("effective_magnetization_Apm")
    unit_response = M is None
    if not unit_response and (not np.isfinite(M) or M <= 0):
        raise ValueError("Mは正のA/m値か、未定を示すnullとしてください。")
    Mc = 1.0 if unit_response else M
    # 1 A/mで計算したTを「1 kA/mあたりのµT」へ換算。
    scale = 1e9 if unit_response else 1e3
    unit = "uT_per_kApm" if unit_response else "mT"
    bysign = cfg.get("sensor_By_sign_relative_to_model_Y")
    if bysign not in [None, -1, 1]:
        raise ValueError("sensor_By_sign_relative_to_model_Yはnull、+1、-1です。")
    source_csv = config_path.parent / cfg["coordinate_csv"]
    records = read_shapes(source_csv)
    shapes = [discretize(r["xyz_m"], n) for r in records]
    observer = observer_from_initial(shapes[0], cfg)
    out = config_path.parent / cfg["output_directory"]
    out.mkdir(parents=True, exist_ok=True)
    totals_rows, element_rows, region_rows = [], [], []
    fields_by_model = {}
    regions = np.minimum(np.arange(n) * 3 // n, 2)
    for kind in cfg["source_models"]:
        values = []
        for shape in shapes:
            if np.min(np.linalg.norm(shape["centers"] - observer, axis=1)) < 1e-8:
                raise ValueError("観測点が要素の中心と一致します。")
            values.append(element_fields(sources_for(shape, cfg, Mc, kind), observer))
        values = np.asarray(values)
        total = values.sum(axis=1)
        if not np.isfinite(values).all():
            raise ValueError("非有限な磁場です。観測点と磁石の位置関係を確認してください。")
        fields_by_model[kind] = total
        loading = [i for i,r in enumerate(records) if r["branch"] in ["out","turn"]]
        i_reference = max(loading, key=lambda i: records[i]["displacement_mm"])
        normalizer = total[i_reference,1]-total[0,1]
        normalizable = abs(normalizer) > np.finfo(float).eps * max(np.max(abs(total)), 1e-30) * 100
        for i, meta in enumerate(records):
            base = dict(source_model=kind, record=meta["record"], nominal_displacement_mm=meta["displacement_mm"],
                        branch=meta["branch"], video_s=meta["video_s"])
            delta = total[i] - total[0]  # 復路も同じ初期値を引く。復路だけ再ゼロ補正しない。
            row = base.copy()
            for j, axis in enumerate("XYZ"):
                row[f"B{axis}_model_{unit}"] = total[i, j] * scale
                row[f"delta_B{axis}_model_{unit}"] = delta[j] * scale
            row[f"Bnorm_{unit}"] = np.linalg.norm(total[i]) * scale
            row[f"delta_Bnorm_{unit}"] = (np.linalg.norm(total[i]) - np.linalg.norm(total[0])) * scale
            row[f"norm_delta_Bvector_{unit}"] = np.linalg.norm(delta) * scale
            row["normalization_reference_record"] = records[i_reference]["record"]
            row["delta_BY_normalized_by_loading_endpoint"] = delta[1]/normalizer if normalizable else ""
            if bysign is not None:
                row[f"delta_By_sensor_axis_{unit}"] = bysign * delta[1] * scale
            totals_rows.append(row)
            for k in range(n):
                e = dict(**base, element=k+1, reference_s_center_mm=(k+0.5)/n*cfg["magnetic_free_length_mm"],
                         region=["root_third", "middle_third", "tip_third"][regions[k]])
                for j, axis in enumerate("XYZ"):
                    e[f"B{axis}_{unit}"] = values[i,k,j] * scale
                    e[f"delta_B{axis}_{unit}"] = (values[i,k,j]-values[0,k,j]) * scale
                element_rows.append(e)
            for region in range(3):
                mask = regions == region
                e = dict(**base, region=["root_third", "middle_third", "tip_third"][region])
                e[f"delta_BY_{unit}"] = (values[i,mask,1].sum()-values[0,mask,1].sum()) * scale
                region_rows.append(e)
    for name, data in [("field_totals.csv",totals_rows), ("element_contributions.csv",element_rows),
                       ("region_contributions.csv",region_rows)]:
        save_csv(out/name, list(data[0]), data)
    # 配置を必ず画像で確認する。センサは初期に置いた位置から動かさない。
    fig, ax = plt.subplots(figsize=(7,8))
    for r, shape in zip(records, shapes):
        ax.plot(shape["nodes"][:,1]*1e3, shape["nodes"][:,2]*1e3, lw=.8, alpha=.45)
    ax.scatter(observer[1]*1e3,observer[2]*1e3,c="red",marker="x",s=80,label="Fixed observer (assumed placement)")
    ax.scatter(0,0,c="black",s=25,label="A origin")
    ax.invert_yaxis();ax.set_aspect("equal",adjustable="datalim")
    ax.set_xlabel("Model Y = image right [mm]");ax.set_ylabel("Model Z = image down [mm]")
    ax.legend(fontsize=8);ax.grid(alpha=.3);fig.tight_layout();fig.savefig(out/"01_geometry_check.png",dpi=180);plt.close(fig)
    fig, ax = plt.subplots(figsize=(8,5))
    for kind, total in fields_by_model.items():
        db = (total[:,1]-total[0,1]) * scale
        outidx=[i for i,r in enumerate(records) if r["branch"] in ["out","turn"]]
        backidx=[i for i,r in enumerate(records) if r["branch"] in ["turn","return"]]
        for idx,mark,name in [(outidx,"o","out"),(backidx,"s","return")]:
            ax.plot([records[i]["displacement_mm"] for i in idx],db[idx],marker=mark,label=f"{kind} {name}")
    ax.set_xlabel("Nominal displacement label [mm]")
    ax.set_ylabel("Delta model By [microtesla per kA/m]" if unit_response else "Delta model By [mT]")
    ax.set_title("Unit magnetization response - NOT measured field" if unit_response else "Prescribed magnetization model")
    ax.legend();ax.grid(alpha=.3);fig.tight_layout();fig.savefig(out/"02_delta_By.png",dpi=180);plt.close(fig)
    fig, ax = plt.subplots(figsize=(8,5))
    for kind in fields_by_model:
        data = [r for r in totals_rows if r["source_model"] == kind]
        ax.plot([r["nominal_displacement_mm"] for r in data],
                [r["delta_BY_normalized_by_loading_endpoint"] for r in data],".-",label=kind)
    ax.set_xlabel("Nominal displacement label [mm]")
    ax.set_ylabel("Delta model By / Delta model By at loading endpoint")
    ax.set_title("Normalized curve shape; amplitude agreement is not evaluated")
    ax.legend();ax.grid(alpha=.3);fig.tight_layout();fig.savefig(out/"04_normalized_By.png",dpi=180);plt.close(fig)
    for kind in fields_by_model:
        fig, ax=plt.subplots(figsize=(8,5))
        for name in ["root_third","middle_third","tip_third"]:
            data=[r for r in region_rows if r["source_model"]==kind and r["region"]==name]
            ax.plot([r["nominal_displacement_mm"] for r in data],[r[f"delta_BY_{unit}"] for r in data],".-",label=name)
        total=fields_by_model[kind]
        ax.plot([r["displacement_mm"] for r in records],(total[:,1]-total[0,1])*scale,"k.-",lw=2,label="sum")
        ax.set_xlabel("Nominal displacement label [mm]");ax.set_ylabel(f"Delta model By [{unit}]")
        ax.legend();ax.grid(alpha=.3);fig.tight_layout();fig.savefig(out/f"03_region_contributions_{kind}.png",dpi=180);plt.close(fig)
    metadata=dict(config=cfg,magpylib_version=magpy.__version__,field_mode="unit_magnetization_response_not_physical_prediction" if unit_response else "prescribed_M_prediction",
                  field_output_unit=unit,observer_fixed_model_mm=(observer*1e3).tolist(),
                  source_csv_sha256=hashlib.sha256(source_csv.read_bytes()).hexdigest(),
                  image_shape_status="provisional 2D side-face midpoint geometry; no full 3D calibration",
                  axis_definition="X=width/out of image; Y=image right, bending and thickness; Z=image down",
                  sensor_Y_sign_calibrated=bysign is not None,
                  mechanics_assumption="planar, inextensible homogeneous specimen; equal normalized arc-length cells each assigned L_ref/N and fixed volume; no material-point tracking",
                  fixed_magnetic_volume_m3=cfg["width_mm"]*cfg["thickness_mm"]*cfg["magnetic_free_length_mm"]*1e-9,
                  initial_and_final_projected_length_mm=[shapes[0]["projected_length_m"]*1e3,shapes[-1]["projected_length_m"]*1e3],
                  omitted="particle rotation relative to matrix; magnetic-moment magnitude changes; self-consistent demagnetization; magnetic material inside clamp; 3D out-of-plane deformation",
                  cuboid_status="optional finite-cross-section approximation on same 1D centerline; not exact curved solid and not a ground truth")
    (out/"run_metadata.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Magpylib",magpy.__version__)
    print("Output:",out)
    print("Observer [model X,Y,Z] mm:",observer*1e3)
    print("MODE:",metadata["field_mode"],"UNIT:",unit)
    print("First open 01_geometry_check.png and check sensor side, distance and height.")
    if bysign is None:
        print("Sensor Y positive direction is unregistered: output is model By, not calibrated Arduino By.")
    return dict(records=records,shapes=shapes,observer=observer,fields=fields_by_model,
                unit=unit,scale=scale,output_directory=out,config=cfg)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=HERE/"config.json")
    args=parser.parse_args()
    run(args.config)
