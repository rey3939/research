**Latest revision: [record17 = video193s (v3)](return17-193s-v3/README.md).**

Previous revision: [record17 = video180s (v2)](return17-180s-v2/README.md).

# t=4 mm, zs=20 mm: new-video shape analysis

- [Coordinates, Excel and explanation PDF ZIP](t4_zs20_shape_coordinates.zip)
- [Full bundle with overlays and lower-boundary comparisons](t4_zs20_shape_reanalysis_full.zip)
- [All 17 poses](all_17_centerlines_t4.png)
- [Smooth blue boundary near A and B](smooth_blue_boundary_review.png)

Choose a ZIP, then click **Download raw file**. Original video is not included.

17 states, 101 points per state. The artificial inward turns of the blue right boundary near A/B were removed as requested. A height retained; the midpoint was recomputed. Lower left boundaries were checked against native image contrast.

CSV: latest t4,zs20, attachment order 1, confirmed by user. No synchronization cue: estimated video time = CSV time - 15.6718335 s. Motion after the final measurement is recorded separately and excluded from the correspondence. One missing timing-profile frame at 170.48 s is after the final measurement.

Provisional 2D selected-side-face midpoint geometry, one initial 40 mm scale, no nominal-displacement or magnetic/elastic fit. B is not the fishing-line loading point. Image-derived B horizontal displacement is about 4.83 mm at the nominal 4 mm state and 0.51 mm at final nominal 0 mm; absolute displacement accuracy requires separate calibration.

Existing Magpylib shape reader and 100-element discretization verified for all 17 states.
