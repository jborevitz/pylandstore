# pylandstore

**The earthworks: where to cut, what shape, and what it costs.**

Contours, weirs, ponds, spillways and walking trails — the geometry of intervention on
sloping land, and the cut-and-fill arithmetic that says whether a line can actually be
built. Catching water is the easy part. Keeping it is harder than most people expect,
because the same atmospheric demand that dries a paddock also empties a dam, and on
steep ground the shape a storage is forced into makes the difference between losing a
tenth of it a year and losing all of it.

This package handles the geometry and the energy: what section fits a given ground
slope, how much cut and fill a line implies, how deep a given volume sits on a given
grade, how much surface that forces it to expose, what the surface loses to evaporation
over a year, where along a channel a weir intercepts the most catchment, and what it
costs in lifting energy or solar panels to raise water to where it is wanted.

**It stops at the specified earthwork.** Whether a cut actually wets the ground below
it is a water question, answered by [`pychannelform`](https://github.com/jborevitz/pychannelform)
for surface routing and [`pysoilwater`](https://github.com/jborevitz/pysoilwater) for
what the soil will accept and hold. This repo can show you the cut; it cannot tell you
whether the cut works.

It is the end of the chain, and it reuses the front of it: the evaporative demand
that drives the loss estimates is the same per-cell field computed in
[`pyterrainsol`](https://github.com/jborevitz/pyterrainsol), and the channel lines the
weir siting ranks come from
[`pychannelform`](https://github.com/jborevitz/pychannelform).

## Where this sits

Seven small packages, one chain. Each does one thing and each is useful on its own.

| package | reads | gives you |
|---|---|---|
| [pylidarterrain](https://github.com/jborevitz/pylidarterrain) | classified airborne LiDAR | the ground surface a plant actually stands on: slope, aspect, how much sky it can see |
| [pyterrainsol](https://github.com/jborevitz/pyterrainsol) | that surface + daily weather | light and evaporative demand, cell by cell, day by day |
| [pyterrainwind](https://github.com/jborevitz/pyterrainwind) | that surface + reanalysis wind | wind exposure, and the extra demand it carries |
| [pychannelform](https://github.com/jborevitz/pychannelform) | that surface | where the water goes: catchments, channels, long profiles |
| **pylandstore** (this one) | channels + demand | **where to hold water, and what it costs to move it uphill** |
| [pylandgraze](https://github.com/jborevitz/pylandgraze) | all of the above + a herd | where the animals should be, hour by hour and season by season |

## Quickstart

```python
from pylandstore import (depth_for_volume, area_per_volume, flood_storage,
                         backwater_wedge, priestley_taylor_open_water,
                         annual_loss_fraction, lift_energy, solar_yield)
```

## What it found at 845 Avonside

![Storage geometry](docs/storage_geometry.png)

*Left: annual evaporative loss against depth. **A 50 m³ wedge on 5% ground loses 247%
of its own volume per year** — it cannot hold water at all without refilling several
times over. The same volume on 40% ground is forced to 2.83 m deep and loses 88%; a
vertical-sided 3 m slot loses 42%, and shaded, **8%**. Right: total storage
achievable in 300 m of a 40% channel, annotated with open-wedge loss.*

The counter-intuitive result is that steep ground is *better* for storage, because it
forces depth. Shallow water on flat ground has nearly all of its volume within reach
of the atmosphere. Depth and shade are worth more than capacity: the thirty-fold
range above comes entirely from geometry, with no change in how much water went in.

![Water scheme](docs/water_scheme.png)

*Storage sites in series. The intake at 1007.7 m gravity-feeds a buffer tank 31 m
below it; one solar lift of 201 m raises water to a bench at 1177 m. **Staging saves
no energy** — lift is ρgH regardless of how many steps it takes — but it buys a
still-water intake and lets a pump run continuously instead of chasing flow.*

![Weir siting](docs/weir_siting.png)

*Candidate gully segments on drainage lines, and weir sites ranked by intercepted
area. **Leverage is in the main channel, not at the top of the catchment: three dams
at the head intercept 9% of the bowl between them.** The instinct to build small and
high is the expensive way to catch very little.*

### Which contour to build on, and what the cut does to the wetness index

![Nine working contours on the 1 m surface](docs/contour_siting.png)

*The 46.8 ha title with nine candidate lines, the priority three heavy. Yellow markers
are the 32 places a contour crosses a ridge — the only places a spillway belongs.*

Five things decide whether a contour line is worth building on, and they travel to any
property: it crosses **saddles**, water can spill through them in a flood; it has
**length inside the boundary**, which is the only length you can build; it catches
**several creek branches** rather than one; it meets a creek where that creek
**arrives on or leaves** the property; and successive lines sit about **40 m apart**
vertically. `score_levels` measures the first four and `select_levels` applies the
fifth as a constraint.

Scoring the nine candidates above separates them sharply. **981 m carries 1227 m of
line inside the boundary, two saddles and five creek branches; 1192 m scores zero on
every criterion** and survives only because someone liked the look of it. Weight the
boundary crossings by contributing **area**, not count: one level here clips eight
rills of 0.5–4.6 ha and outranks, on a naive count, the level that catches a single
9.6 ha creek.

The 40 m rule is worth stating as a constraint rather than a preference, because it
can be **incompatible with keeping two lines you want**. Two levels 21 m apart cannot
both survive it, and no reshuffle of the others saves them.

#### A fixed elevation does nothing

![Four ways of stamping a contour into a DEM](docs/contour_stamp_test.png)

*Flow paths over a synthetic 20% plane. Setting the contour cells to a constant height
leaves every path crossing exactly where it crossed before.*

The intuitive edit — give every cell on the contour the same elevation — moves water
**0.0 m sideways**. A one-cell flat strip is not a barrier, because the steepest
descent out of a flat cell is still downslope. A raised bank moves flow 118 m along
the line and a graded cut 178 m, and both work by **elevation difference from their
neighbours**, which is why `stamp_contour` takes offsets from local ground.

Two traps follow. A **dead-level crest** is not buildable on steep ground: holding the
crest at a constant elevation on a 53% median slope needs a median 1.25 m of fill and
leaves the earthwork 574 m³ short over 0.8 km. Referencing both the cut and the spoil
to *local* ground instead is balanced by construction — 1738 m³ against 2004 m³ over
5.8 km here. And a **level cut has no direction the model can know**: which way water
runs along it is decided by the depression fill breaking a tie. Dead-level contours
genuinely do run both ways in the field depending on rain and saturation, so grade the
model both ways and carry the pair rather than trusting one.

#### What it actually changes

![Wetness index before and after](docs/twi_before_after.png)

*5.8 km of 30 cm cut and bank on the nine lines, routed at 1 m.*

Median ln(a/tanβ) over the title goes 5.06 → 4.96 and the share of ground above 8 goes
5.2% → 5.1%. Away from the 0.28 ha of new ponded ground the median change is **exactly
zero**, with p5 −1.30 and p95 +0.43, and 15% of the title moves by more than 0.5.

**Read the negative side carefully, because it is easy to misread as harm.** The `a` in
ln(a/tanβ) is *surface* contributing area, so intercepting runoff on a contour removes
that area from the cells below and the index records it as drying. That is the works
doing their job, not damage: the index has no infiltration term, so water held in a
swale leaves the accounting entirely instead of recharging the soil beneath and moving
on downslope as subsurface flow. **A steady-state wetness index cannot answer a
soil-water question** — it knows slope and upslope area and nothing else.

The soil-water sizing is a different and more useful calculation. Each metre of a
1 m × 0.3 m swale holds **300 L** and empties into the profile in **5.0–7.4 hours**,
the two ends being the measured Ksat of the upper forest (60.6 mm/h) and of the
woodland (40.6 mm/h). Against a median specific contributing area of 34 m² per metre of
contour (p95 353), a single storm delivers 325 L/m on wettable soil and 1213 L/m if
the litter is repellent — so **53% to 85% of the line fills and spills**. These
structures are therefore infiltration devices that are overwhelmed by the big events,
not storages that capture them, and sizing them belongs to an event water balance
rather than to a terrain index.

> A note on resolution. The 1 m surface here is rebuilt from a point cloud in which
> **63% of 1 m cells carry no ground return at all**. It adds no terrain detail over a
> 3 m build; it exists because a 30 cm structure cannot be imposed on a 3 m cell. Nor
> can it be built fine and averaged down — the same earthwork offset 0, 1 and 2 m from
> a 3 m grid keeps 0.93, 0.40 and 0.53 m of its 1.10 m relief.


## Methods

The conventions this package enforces, the traps it exists to prevent, and what it
deliberately does not do are in **[`docs/methods.md`](docs/methods.md)**.

Methods and results are kept apart on purpose. The methods travel to any site and
will be re-checked against new ground and simulated data; the findings above are one
46 ha property in the Snowy Monaro, some of them specific to it and some likely to
generalise. Either can then be argued with without disturbing the other.
