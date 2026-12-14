# Shape inputs for PME magnetic field calculations (2026-12-15)

[Download all four CSVs, metadata and Japanese instructions](PME_shape_inputs_t1-t4_20261215.zip). Choose **Download raw file**.

| Thickness | Input CSV | Selected revision |
|---|---|---|
| 1 mm | [shape_t1mm.csv](shape_t1mm.csv) | selected-side-face, all17, v5 |
| 2 mm | [shape_t2mm.csv](shape_t2mm.csv) | final export |
| 3 mm | [shape_t3mm.csv](shape_t3mm.csv) | B-near red-edge correction v2 |
| 4 mm | [shape_t4mm.csv](shape_t4mm.csv) | record17 replaced by193.002722s, v3 |

The files are byte-identical copies of the chosen revision, with shorter names. Exact originals and SHA256 are recorded in source_manifest.json.

Group by `record`, order by `point`, read `side_center_x_mm_provisional` and `side_center_z_mm_provisional` as the2D selected-face midpoint coordinates in mm. Existing Magpylib read_shapes maps these to model (X,Y,Z)=(0,image-x,image-z) and converts mm to m.

17 states x101 points in each CSV. Model thickness, width10mm and M are separate inputs. Coordinates are provisional2D projected geometry with origin at initial A; align the sensor coordinates to the same origin and axes.

The videos correspond to zs20mm, trial1. **t4 record17 is user-selected193s, not synchronized with magnetic CSV17; exclude that point from simultaneous magnetic validation.** Other time correspondences remain estimated without a synchronization cue.
