# t=4 mm, zs=20 mm: round trip

Three files each contain 17 records following 0, 0.5, ..., 4, 3.5, ..., 0 mm. Each direction has three repeats; directions are not pooled. The single 4 mm peak is shared by both branches. No additional conversion or zero subtraction is applied.

The main CSV has 9 ascending displacements and 19 columns: y, outward Bx(mean,-SD,+SD), outward By, outward Bz, return Bx, return By, return Bz. The native SMP has 6 series with matched legend entries and embeds the CSV. Outward colors are blue/red/green; return colors are sky blue/orange/light green. A supplementary 17-row CSV preserves acquisition order. Error bars are sample SD across the three window means at the same displacement and direction (n=3, ddof=1).

Native structure, column references, statistics, peak sharing and embedded values have been checked. The new 6-series rendering has not been tested in Sma4. Axis bounds are inferred from Clear Scale examples, not calculated in Sma4 itself. Some Bx values plateau near 3.80086 mT, suggesting saturation; values are kept as recorded.
