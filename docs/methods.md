# pylandstore — methods

Conventions, traps and limitations. Findings from the block this was developed on are in the [README](../README.md).


## Three results worth knowing before you dig

**Surface area per cubic metre depends only on depth, not grade.** A wedge with a
sloping floor gives `A/V = 2/h`; a vertical-sided slot gives `1/h`. Evaporative loss
follows directly, so depth is the design variable and vertical sides are not a
refinement but the whole intervention.

**Grade still matters, because it fixes the depth you get.** 50 m³ in a 5 m width is
1.02 m deep on 5% ground and 2.83 m deep on 40% ground. Steep land therefore yields
deep, low-evaporation stores and gentle land yields shallow, lossy ones — the
opposite of the intuition that flat ground is better for water.

**Staging a pump up a hillside saves no energy.** Lift is ρgH whatever the number of
stages; extra stages only add losses. Stage for operational reasons — a still-water
intake, continuous running, a mid-slope offtake — not for efficiency.

## Two bugs this module exists to prevent

`flood_storage` **requires** a catchment mask. A dam impounds only its own catchment;
an unmasked flood-fill escapes down-valley. On a 47 ha farm the unmasked version
returned 57 million cubic metres.

`backwater_wedge` integrates the wedge along the surveyed bed instead of dividing by a
local grade. The division form hits zero grade on flat cells and produced both
zero-length backwaters and a 1250 m³ artefact.

## Evaporation numbers are modelled

`priestley_taylor_open_water` assumes `Rn = 0.60 Rs` and `Δ/(Δ+γ) = 0.55` near 10 °C.
Both are assumptions, not measurements. State them wherever the number is quoted.

## A fixed elevation on contour cells is not an intervention

Setting a one-cell-wide strip to a constant height moves water **0.0 m sideways** on a
synthetic 20% plane: the steepest descent out of a flat cell is still downslope, so
every flow path crosses where it always crossed. A raised bank moves flow 118 m along
the line, a bank with a deliberate low point sends all of it through that point, and a
cut graded at 0.25% moves it 178 m to a single outlet. `stamp_contour` therefore takes
offsets from local ground, never an absolute level.

## Reference the cut and the spoil to LOCAL ground

A dead-level crest is unbuildable on steep ground, because the bank grows to meet
ground falling away beneath it: on a 53% median slope that is a median 1.25 m of fill,
p90 1.95 m, and a 574 m³ shortfall over 0.8 km of line. Referencing both offsets to
local ground is balanced by construction — 1738 m³ cut against 2004 m³ fill over
5.8 km. Water is held while `cut + bank > offset × slope`, so a 0.3 m cut with its
spoil in the next metre holds on any ground under 60%.

## A level cut has no direction a steady-state model can know

Which way water runs along a dead-level swale is decided by the depression fill
breaking a tie, not by physics. Mulloon-style dead-level contours genuinely run both
ways in the field depending on rain and antecedent saturation, and D8, D-infinity and
MFD all assign one direction per cell from geometry alone. Grade the model both ways
and carry the pair; where the two agree the result is robust to what the router cannot
see, and where they diverge that divergence is the uncertainty.

## Put the spillway in; do not let the fill find it

Left alone, depression filling picks the lowest cell on a crest as the outlet, and it
will not pick the ridge. `spillway_points` returns every place a contour crosses a
sub-catchment divide — merged within a tolerance, because one ridge crossed obliquely
is one spillway — and `stamp_contour` takes a notch mask so the crest is lowered where
you intend.

## Weight boundary crossings by area, not count

A level that clips a fan of rills otherwise outranks one that catches a real creek. On
the block this was built for, one level scored eight crossings of 0.5–4.6 ha each
while the level that matters scored three, one of which carried 9.6 ha.

## The separation rule is a constraint, not a score

Roughly 40 m of vertical separation keeps successive lines working as a system rather
than as one wide structure. It is applied in `select_levels` as a band, not as a term
to be traded off, and it can be **incompatible with keeping two lines you want**: two
levels 21 m apart cannot both survive it and no reshuffle of the others saves them.

## A wetness index cannot answer a soil-water question

The `a` in ln(a/tanβ) is surface contributing area. Intercepting runoff on a contour
removes that area from the cells below, and the index records it as drying — which is
the intervention working, not damage. There is no infiltration term, so water held in
a swale leaves the accounting rather than recharging the profile. Size these
structures against an event water balance: a 1 m × 0.3 m swale holds 300 L/m and
empties in 5.0–7.4 hours across the measured Ksat range (60.6 mm/h in the upper
forest, 40.6 in the woodland), against 325 L/m delivered by one storm on wettable
soil and 1213 L/m on repellent litter. Carry both ends of a borrowed constant rather
than a midpoint — the span is the result.

## Resolution: impose the structure, never average it down

A 30 cm structure cannot be carried by a 3 m cell, and it cannot be built at 1 m and
aggregated: the same earthwork offset 0, 1 and 2 m from a 3 m grid retains 0.93, 0.40
and 0.53 m of its 1.10 m relief, so the represented structure depends on where the
pixel edges fall. Build at the finer resolution and route there. Be honest about what
the fine grid is: at Avonside 63% of 1 m cells carry no ground return at all, so the
1 m surface adds no terrain detail — it exists only to carry the design.
