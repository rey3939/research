# t=2 mm, zs=20 mm: new-video shape analysis

The new video was restored from 57 volumes. The user confirmed CSV trial 1, the revised root A and the selected side-face range. All 17 loading/unloading states are represented by 101 nodes each.

- [Coordinates, Excel, metadata and Japanese report](t2_zs20_coordinates_20261215.zip)
- [Full bundle: all overlays, comparisons and original-resolution grayscale crops](t2_zs20_shape_analysis_20261215_full.zip)
- [Initial 0 mm lower-face comparison](preview_initial_0mm.png)
- [4 mm lower-face comparison](preview_peak_4mm.png)
- [Return 0 mm lower-face comparison](preview_return_0mm.png)

Native image texture guides the shape. Lower reference edges and junction corners were transferred using lower-face image correspondences, checked against the enlarged images and smoothed. No elastic model or field fitting was used.

Time association is estimated without a sync cue: the main matching uses video time = CSV time - 3.7341 s. The chosen 17 recording windows fall in 17 distinct input-hold intervals. This is not independently validated sub-second synchronization. Shape comes from a representative frame, not a time-averaged shape.

Coordinates remain provisional 2D projections. A single scale is obtained from the initial 40 mm projected black-part length. No independent x/y scale calibration, perspective correction or 3D centroid reconstruction is claimed. The image matching residual is not the total contour uncertainty. Raw video is not published here.
