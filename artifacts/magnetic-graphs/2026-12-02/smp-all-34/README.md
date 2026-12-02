# Native Sma4 files for 34 conditions

34 SMPs with embedded data and companion CSVs. Style and signed error-bar settings are inherited from the user-supplied SMP. Mean ± sample SD (3 repeats on the same specimen); data already in mT.

## Axis range limitation

The t=1 mm, zs=5 mm file uses the user-saved Clear Scale values exactly. The t=1 mm, zs=0 mm file uses the first user-supplied axis values. For other nonzero conditions, bounds are inferred by rounding mean extrema outward to two significant digits; ticks use a 1/2/5 series. This matches the two supplied range examples but has not been verified to reproduce Sma4 Clear Scale in general. Sma4 was not run to apply Clear Scale in bulk. Two all-zero conditions (t=3/4 mm, zs=-10 mm) use a fallback range of -0.01 to +0.01 mT. Error bars can extend beyond the axis because bounds use means. See axis_ranges.csv and Japanese notes in the ZIP.

Native file structure, source data, styles, embedded values, and ZIP checksums were verified. Rendering of generated files in Sma4 has not been tested.
