"""The contour swale as a design, not as pixels.

A raster edit answers "what does the surface look like after we dig" at one
resolution and loses the intent. This module holds the intent: an alignment at
a design level, plus a cross-section rule, from which a surface can be produced
at whatever resolution the question needs.

The rule set (Justin Borevitz, 2026-11-28):

    invert   0.15 m below the design level, dead level along the line
    crest    0.15 m above the design level, dead level along the line
             -> 0.30 m from invert to crest
    base     0.3 m flat invert -- narrow on purpose, this is a conduit
    bank     0.3 m flat top, the same, which makes the section symmetric
    batter   1.5:1 (56 deg) on every cut and fill face
    width    3.0 m total, perpendicular, measured where the faces daylight
    ground   no line on slopes above 100%, where a batter cannot daylight at all
    spill    0.10 m below crest, at the ridge crossings
    bays     cross-wall at crest level every 20 m

Two things fall out of that spec and neither is obvious.

**Symmetry is what balances the earthwork.** With equal base and bank top the
cut and fill wedges are mirror images about the contour, so cut equals fill at
every ground slope, with nothing to cart. An asymmetric section does not: a 1 m
base against a 0.4 m bank leaves roughly 70% of the cut over, and widening the
bank to absorb it busts the 3 m corridor above about 40% ground.

**Both levels come from the CONTOUR, never from the ground beside them.** A
trench cut to a constant depth below local ground follows the ground's own
wander and drains along itself, holding about a fifth of its nominal volume.
Taken from the contour it holds all of it -- but only in bays, because a
dead-level trench with open ends is a drain, not a store.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class SwaleSpec:
    """Cross-section and siting rules. Lengths in metres, slopes as rise/run."""

    invert_below: float = 0.15      # invert, below the design level
    crest_above: float = 0.15       # crest, above the design level
    base_width: float = 0.3         # flat invert - narrow on purpose, this is a conduit
    bank_top: float = 0.3           # flat top of the bank; equal to base keeps it balanced
    batter: float = 1.5             # rise over run on cut and fill faces
    max_width: float = 3.0          # total daylighted width, perpendicular
    max_ground_slope: float = 1.0   # no line above this
    spillway_drop: float = 0.10     # below crest, at ridge crossings
    bay_spacing: float = 20.0       # cross-walls at crest level

    @property
    def depth(self) -> float:
        """Invert to crest."""
        return self.invert_below + self.crest_above

    @property
    def symmetric(self) -> bool:
        """A symmetric section balances cut against fill at any ground slope."""
        return abs(self.base_width - self.bank_top) < 1e-12 and \
            abs(self.invert_below - self.crest_above) < 1e-12


def section(spec: SwaleSpec, ground_slope: float, half: float = 20.0,
            step: float = 0.005):
    """The cross-section on ground falling at ``ground_slope``.

    x runs perpendicular to the line, positive upslope, zero at the design
    level. The faces are allowed to daylight wherever they do; ``width_m`` is
    what that costs, and it is compared against ``spec.max_width`` rather than
    clipped, so an unbuildable section reports as unbuildable instead of
    quietly being truncated.
    """
    x = np.arange(-half, half + step, step)
    ground = ground_slope * x
    zi, zc = -spec.invert_below, spec.crest_above
    design = ground.copy()

    inv = (x >= 0.0) & (x <= spec.base_width)
    design[inv] = zi
    up = x > spec.base_width
    design[up] = np.minimum(ground[up], zi + (x[up] - spec.base_width) * spec.batter)

    top = (x >= -spec.bank_top) & (x <= 0.0)
    design[top] = zc
    dn = x < -spec.bank_top
    design[dn] = np.maximum(ground[dn], zc - (-spec.bank_top - x[dn]) * spec.batter)

    cut = float(np.maximum(ground - design, 0).sum() * step)
    fill = float(np.maximum(design - ground, 0).sum() * step)
    water = float(np.where((x >= 0.0) & (design < zc), zc - design, 0.0).sum() * step)
    touched = np.abs(design - ground) > 1e-9
    width = float(np.ptp(x[touched])) if touched.any() else 0.0
    return dict(x=x, ground=ground, design=design, cut_m2=cut, fill_m2=fill,
                water_m2=water, width_m=width, spoil_surplus_m2=cut - fill,
                fits=width <= spec.max_width + 1e-9)


def max_ground_slope_fitting(spec: SwaleSpec, tol: float = 1e-4) -> float:
    """Steepest ground on which the section still daylights inside max_width.

    At a ground slope equal to the batter the faces are parallel to the hill and
    never daylight, so this is always below ``spec.batter``.
    """
    lo, hi = 0.0, min(0.999, spec.batter - 1e-6)
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if section(spec, mid)["width_m"] <= spec.max_width:
            lo = mid
        else:
            hi = mid
    return lo


def quantities(spec: SwaleSpec, ground_slopes) -> dict:
    """Per-metre cut, fill, water and width over a distribution of ground slopes."""
    s = np.atleast_1d(np.asarray(ground_slopes, dtype=float))
    out = [section(spec, float(v)) for v in s]
    return dict(
        cut_m3_per_m=np.array([o["cut_m2"] for o in out]),
        fill_m3_per_m=np.array([o["fill_m2"] for o in out]),
        water_m3_per_m=np.array([o["water_m2"] for o in out]),
        width_m=np.array([o["width_m"] for o in out]),
        fits=np.array([o["fits"] for o in out]),
    )


def stamp(dem, level, line_cells, upslope_row, upslope_col, spec: SwaleSpec,
          bay_stations=None, spillway_cells=None, res: float = 1.0):
    """Apply the design to a raster at whatever resolution ``dem`` happens to be.

    ``line_cells`` is a boolean mask of the cells the alignment passes through;
    ``upslope_row``/``upslope_col`` are unit upslope offsets per cell, taken from
    a smoothed gradient. Cells within the cut half-width go to the invert and
    cells within the bank half-width to the crest, both measured from the
    contour, never from the ground.
    """
    out = np.array(dem, dtype=float, copy=True)
    zi, zc = level - spec.invert_below, level + spec.crest_above
    rows, cols = np.nonzero(line_cells)
    ny, nx = out.shape
    n_cut = max(1, int(round(spec.base_width / res)))
    n_bank = max(1, int(round(spec.bank_top / res)))

    for k in range(1, n_cut + 1):
        rr = np.clip(rows + upslope_row[rows, cols] * k, 0, ny - 1)
        cc = np.clip(cols + upslope_col[rows, cols] * k, 0, nx - 1)
        out[rr, cc] = np.minimum(out[rr, cc], zi)
    for k in range(1, n_bank + 1):
        rr = np.clip(rows - upslope_row[rows, cols] * k, 0, ny - 1)
        cc = np.clip(cols - upslope_col[rows, cols] * k, 0, nx - 1)
        out[rr, cc] = np.maximum(out[rr, cc], zc)

    if bay_stations is not None:
        for (r, c) in bay_stations:                      # cross-walls span the trench
            for k in range(0, n_cut + 1):
                rr = int(np.clip(r + upslope_row[r, c] * k, 0, ny - 1))
                cc = int(np.clip(c + upslope_col[r, c] * k, 0, nx - 1))
                out[rr, cc] = zc
    if spillway_cells is not None:
        for (r, c) in spillway_cells:
            out[r, c] = zc - spec.spillway_drop
    return out
