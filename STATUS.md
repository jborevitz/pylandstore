# Status

Last updated 24 December 2026.

## Done

- **Eva's pond moved to P981** in `tests/water_scheme_summary.csv` and `docs/water_scheme.png`. `docs/water_scheme.py` recalculates the pond from the LiDAR and draws the figure.

| | old row (P962 pump site) | Eva's pond, P981 |
|---|---|---|
| creek bed | 962.3 m | 980.7 m |
| storage behind a 5 m dam | 1008 m³ | 1596 m³ |
| catchment | 85.8 ha | 46.4 ha |

## Decisions

- Eva's pond is P981, 654656 E, 5966384 N (Justin, 24 December; recorded in `pylidarterrain/STATUS.md`).
- Same method as before: `flood_storage` on the 3 m surface, water level 5 m above the creek bed, masked to the dam's own catchment. It returns the old 1008 m³ at P962.
- The other rows of the table are unchanged.

## Open questions for Justin

- **Where should the wall go?** The south creek (11.2 ha) joins about 10 m below the P981 point, so the 46.4 ha covers only two of the three creeks. A wall just below that junction (654665.5 E, 5966378.5 N, bed 979.3 m) would catch 57.7 ha and hold 1489 m³. At P981 the wall would also have to close off about 45 m of ground, much of it along the south creek, against about 30 m at the lower spot.

## To check

- **Older catchment areas are too small.** They came from a surface that stopped at N 5966000, which cuts off the southern headwaters. The full surface gives 46.4 ha at P981; cutting it at that line gives 44.1 ha, the published profile's value. `tests/jacobs_creek_weirs.csv`, `docs/weir_siting.png` and the profile in `pychannelform` still carry the older areas.

## Where things are

- LiDAR clip: `pylidarterrain/data/point_clouds`. It holds the whole P981 catchment, but cuts off the north creek that joins at P962, so do not take the P962 catchment from it.
- Creek profile: `pychannelform/tests/jacobs_creek_profile.csv`.
