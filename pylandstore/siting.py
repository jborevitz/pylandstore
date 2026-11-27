"""Where to put a contour bank, and what it does to the routing surface.

Five things decide whether a contour line is worth building on, and they are the
same five on any property:

1. it crosses SADDLES -- passes water can spill through in a flood;
2. it has LENGTH INSIDE THE BOUNDARY, which is the only length you can build;
3. it catches MULTIPLE CREEK BRANCHES rather than one;
4. it meets a creek where that creek ARRIVES ON or LEAVES the property;
5. successive lines sit about 40 m apart vertically.

The fifth is a constraint, not a score: it is applied by `select_levels`, which
picks the highest-scoring chain whose gaps all fall inside the band.

Two results from the block this was developed on are worth knowing before you use it.

A FIXED ELEVATION ON THE CONTOUR CELLS DOES NOTHING.  Setting a one-cell-wide strip
to a constant height leaves every flow path crossing exactly where it crossed before
(mean lateral displacement 0.0 m on a synthetic 20% plane).  The steepest descent out
of a flat cell is still downslope.  Only a raised bank or a cut moves water sideways,
which is why `stamp_contour` works in offsets from local ground rather than absolute
elevations.

A DEAD-LEVEL CREST IS NOT BUILDABLE ON STEEP GROUND.  Holding a crest at a constant
elevation means the bank grows to meet ground that falls away beneath it: on a 53%
median slope that is a median 1.25 m of fill and a 574 m3 shortfall over 0.8 km.
Referencing both the cut and the fill to LOCAL ground instead is balanced by
construction and is what `stamp_contour` does.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi

OFFSETS = [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]
_OPPOSITE = {k: 7 - k for k in range(8)}
_DY = np.array([o[0] for o in OFFSETS]); _DX = np.array([o[1] for o in OFFSETS])


def _contours(dem, level):
    """skimage.measure.find_contours, imported lazily (optional dependency)."""
    from skimage.measure import find_contours
    return find_contours(np.asarray(dem, float), float(level))


def divide_network(dem_filled, flow_dirs, channels, acc_ha, min_trib_ha=2.0):
    """Partition the surface into channel-link sub-catchments; divides are ridgelines.

    A ridge is where two catchments meet.  Thresholding accumulation on a negated
    surface -- the usual trick -- returns broken fragments instead of closed divides,
    so this takes the drainage apart properly: find the junctions where the second
    largest donor exceeds `min_trib_ha`, label the channel links between them, then
    give every hillslope cell the label of the link it drains into.

    Cells are processed in ASCENDING filled elevation so each receiver is resolved
    before its donors.  Returns (labels, boundary), boundary being the ridgelines.
    """
    dem_filled = np.asarray(dem_filled, float)
    flow_dirs = np.asarray(flow_dirs); channels = np.asarray(channels, bool)
    acc_ha = np.asarray(acc_ha, float)
    ny, nx = dem_filled.shape
    d1 = np.zeros((ny, nx), np.float32); d2 = np.zeros((ny, nx), np.float32)
    for k in range(8):
        r, c = np.nonzero((flow_dirs == k) & channels)
        tr, tc = r + _DY[k], c + _DX[k]
        ok = (tr >= 0) & (tr < ny) & (tc >= 0) & (tc < nx)
        v = acc_ha[r[ok], c[ok]].astype(np.float32); tgt = (tr[ok], tc[ok])
        bigger = v > d1[tgt]
        d2[tgt] = np.where(bigger, d1[tgt], np.maximum(d2[tgt], v))
        d1[tgt] = np.maximum(d1[tgt], v)
    junctions = channels & (d2 >= min_trib_ha)
    links, _ = ndi.label(channels & ~junctions, structure=np.ones((3, 3)))
    lab = np.where(channels, links, 0).astype(np.int32); lab[junctions] = 0
    order = np.argsort(dem_filled, axis=None)
    fr, fc = np.unravel_index(order, dem_filled.shape)
    for i in range(fr.size):
        r = fr[i]; c = fc[i]
        if lab[r, c]:
            continue
        k = flow_dirs[r, c]
        if k < 0:
            continue
        tr, tc = r + _DY[k], c + _DX[k]
        if 0 <= tr < ny and 0 <= tc < nx:
            lab[r, c] = lab[tr, tc]
    bnd = np.zeros((ny, nx), bool)
    bnd[:, :-1] |= (lab[:, :-1] != lab[:, 1:]) & (lab[:, :-1] > 0) & (lab[:, 1:] > 0)
    bnd[:-1, :] |= (lab[:-1, :] != lab[1:, :]) & (lab[:-1, :] > 0) & (lab[1:, :] > 0)
    return lab, bnd


def saddles(dem, divide_mask, window=15):
    """Passes: local elevation minima ALONG the divide network.

    A saddle below the ponded level is somewhere water can leave sideways in a flood,
    which is the whole point of putting a bank where one sits.  Returns (row, col, z).
    """
    dem = np.asarray(dem, float); divide_mask = np.asarray(divide_mask, bool)
    z = np.where(divide_mask, dem, np.inf)
    low = divide_mask & (dem <= ndi.minimum_filter(z, size=window) + 1e-6) & np.isfinite(z)
    lab, n = ndi.label(low, structure=np.ones((3, 3)))
    if n == 0:
        return np.zeros((0, 3))
    out = []
    for r, c in ndi.center_of_mass(low, lab, range(1, n + 1)):
        r = int(round(r)); c = int(round(c))
        out.append((r, c, float(dem[r, c])))
    return np.array(out)


def contour_length(dem, level, res, inside=None, min_points=12):
    """(total_m, inside_m) of one contour.  `inside_m` is the length you can build."""
    dem = np.asarray(dem, float)
    ny, nx = dem.shape
    tot = ins = 0.0
    for seg in _contours(dem, level):
        if len(seg) < min_points:
            continue
        step = np.hypot(np.diff(seg[:, 0]), np.diff(seg[:, 1])) * res
        tot += step.sum()
        if inside is not None:
            m = inside[np.clip(seg[:, 0].astype(int), 0, ny - 1),
                       np.clip(seg[:, 1].astype(int), 0, nx - 1)]
            ins += step[m[:-1] & m[1:]].sum()
    return float(tot), float(ins)


def score_levels(dem, levels, res, inside, channels, link_labels, saddle_z,
                 boundary_crossings=None, saddle_tol=4.0, branch_tol=1.5):
    """Score each level on the four measurable criteria.

    `boundary_crossings` is (elevation, contributing_area_ha) for every channel cell
    sitting on the property edge.  WEIGHT CROSSINGS BY AREA, NOT COUNT: a level that
    clips a fan of rills otherwise outranks one that catches a real creek -- on the
    block this was built for, one level scored 8 crossings of 0.5-4.6 ha each while
    the level that actually matters scored 3, one of which carried 9.6 ha.
    """
    dem = np.asarray(dem, float); inside = np.asarray(inside, bool)
    saddle_z = np.asarray(saddle_z, float).reshape(-1)
    rows = []
    for lv in levels:
        _, ins_m = contour_length(dem, lv, res, inside)
        n_sad = int((np.abs(saddle_z - lv) <= saddle_tol).sum()) if saddle_z.size else 0
        band = channels & inside & (np.abs(dem - lv) <= branch_tol)
        n_br = int(len(np.unique(link_labels[band]))) if band.any() else 0
        xha = 0.0
        if boundary_crossings is not None and len(boundary_crossings):
            bc = np.asarray(boundary_crossings, float)
            xha = float(bc[np.abs(bc[:, 0] - lv) <= saddle_tol, 1].sum())
        rows.append(dict(level=float(lv), inside_m=ins_m, saddles=n_sad,
                         creek_branches=n_br, crossing_ha=xha))
    return rows


def select_levels(scores, target_sep_m=40.0, tol_m=10.0, weights=None):
    """Highest-scoring chain of levels whose vertical gaps all fall in the band.

    The separation rule is a CONSTRAINT, not a term in the score: a set that scores
    well but stacks three lines into 18 m of fall is not a plan.  Note the rule can
    be incompatible with keeping two levels you like -- if they sit 21 m apart, no
    reshuffle of the others saves both, and one has to go.
    """
    lo, hi = target_sep_m - tol_m, target_sep_m + tol_m
    lv = np.array([s["level"] for s in scores], float)
    order = np.argsort(lv); lv = lv[order]; sc = [scores[i] for i in order]
    w = weights or dict(inside_m=1.0, saddles=1.0, creek_branches=1.0, crossing_ha=1.0)
    raw = {k: np.array([s[k] for s in sc], float) for k in w}
    val = sum(w[k] * raw[k] / max(raw[k].max(), 1e-9) for k in w)
    best = {i: (val[i], [i]) for i in range(len(lv))}
    for i in range(len(lv)):
        for j in range(i):
            if lo <= lv[i] - lv[j] <= hi and best[j][0] + val[i] > best[i][0]:
                best[i] = (best[j][0] + val[i], best[j][1] + [i])
    k = max(best, key=lambda i: best[i][0])
    return [float(lv[i]) for i in best[k][1]]


def spillway_points(dem, level, divide_mask, inside, res, merge_m=40.0, min_points=12):
    """Where a contour crosses a ridge -- the places to notch the crest deliberately.

    Leaving the fill routine to find the lowest cell on a crest picks the spillway for
    you, and it will not pick the ridge.  Returns (easting_index, northing_index, z)
    in ROW/COL, merged within `merge_m` so one ridge crossed obliquely counts once.
    """
    dem = np.asarray(dem, float); ny, nx = dem.shape
    near = ndi.binary_dilation(np.asarray(divide_mask, bool) & np.asarray(inside, bool),
                               np.ones((3, 3)))
    pts = []
    for seg in _contours(dem, level):
        if len(seg) < min_points:
            continue
        rr = np.clip(seg[:, 0].astype(int), 0, ny - 1)
        cc = np.clip(seg[:, 1].astype(int), 0, nx - 1)
        hit = near[rr, cc] & inside[rr, cc]
        if not hit.any():
            continue
        idx = np.nonzero(hit)[0]
        for grp in np.split(idx, np.nonzero(np.diff(idx) > 3)[0] + 1):
            k = grp[len(grp) // 2]
            pts.append((rr[k], cc[k]))
    out, used = [], np.zeros(len(pts), bool)
    P = np.array(pts, float).reshape(-1, 2)
    for i in range(len(P)):
        if used[i]:
            continue
        d = np.hypot(P[:, 0] - P[i, 0], P[:, 1] - P[i, 1]) * res
        g = (d <= merge_m) & ~used; used |= g
        r = int(round(P[g, 0].mean())); c = int(round(P[g, 1].mean()))
        out.append((r, c, float(dem[r, c])))
    return np.array(out).reshape(-1, 3)


def stamp_contour(dem, level, res, inside, cut=0.30, bank=0.30, notch=0.0,
                  notch_mask=None, min_points=12):
    """Cut a swale on the contour and place the spoil in the next cell downslope.

    Both offsets are measured from LOCAL ground, so the earthwork is cut/fill balanced
    by construction and the bank does not grow on steep ground the way a dead-level
    crest does.  Water is held while `cut + bank > offset * slope`; at a 1 m offset
    that is any ground under 60%.

    Returns (edited_dem, swale_mask, bank_mask).
    """
    dem = np.asarray(dem, float); inside = np.asarray(inside, bool)
    ny, nx = dem.shape
    line = np.zeros((ny, nx), bool)
    for seg in _contours(dem, level):
        if len(seg) < min_points:
            continue
        line[np.clip(seg[:, 0].astype(int), 0, ny - 1),
             np.clip(seg[:, 1].astype(int), 0, nx - 1)] = True
    line &= inside
    out = dem.copy()
    if not line.any():
        return out, line, np.zeros_like(line)
    d = ndi.distance_transform_edt(~line) * res
    bank_m = (d >= res) & (d < 2 * res) & (dem < level) & inside
    out[line] = dem[line] - cut
    out[bank_m] = dem[bank_m] + bank
    if notch and notch_mask is not None:
        nb = bank_m & np.asarray(notch_mask, bool)
        out[nb] -= notch
    return out, line, bank_m
