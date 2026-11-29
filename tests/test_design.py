"""The swale design rules, on cases that can be checked by hand."""
import numpy as np

from pylandstore.design import (SwaleSpec, section, max_ground_slope_fitting,
                                quantities, stamp)

SPEC = SwaleSpec()


def test_invert_to_crest_is_the_specified_depth():
    assert abs(SPEC.depth - 0.30) < 1e-12
    s = section(SPEC, 0.0)
    assert abs(s["design"].max() - SPEC.crest_above) < 1e-9
    assert abs(s["design"].min() + SPEC.invert_below) < 1e-9


def test_the_flats_are_the_specified_widths():
    s = section(SPEC, 0.0)
    at_invert = (np.abs(s["design"] + SPEC.invert_below) < 1e-9).sum() * 0.005
    at_crest = (np.abs(s["design"] - SPEC.crest_above) < 1e-9).sum() * 0.005
    assert abs(at_invert - SPEC.base_width) < 0.02
    assert abs(at_crest - SPEC.bank_top) < 0.02


def test_a_symmetric_section_balances_cut_against_fill_at_every_slope():
    assert SPEC.symmetric
    q = quantities(SPEC, [0.05, 0.15, 0.37, 0.55, 0.80])
    rel = np.abs(q["fill_m3_per_m"] - q["cut_m3_per_m"]) / q["cut_m3_per_m"]
    assert (rel < 0.02).all(), rel


def test_an_asymmetric_section_does_not_balance():
    wide = SwaleSpec(base_width=1.0, bank_top=0.4)
    assert not wide.symmetric
    q = quantities(wide, [0.15, 0.37, 0.55])
    assert (q["cut_m3_per_m"] > 1.5 * q["fill_m3_per_m"]).all()


def test_the_narrow_section_fits_the_corridor_on_any_buildable_ground():
    for g in (0.05, 0.25, 0.50, 0.75, 0.95):
        assert section(SPEC, g)["fits"], g
    assert max_ground_slope_fitting(SPEC) > 0.95


def test_a_wide_section_runs_out_of_corridor_on_steep_ground():
    wide = SwaleSpec(base_width=1.0, bank_top=1.0)
    assert section(wide, 0.15)["fits"]
    assert not section(wide, 0.55)["fits"]
    assert max_ground_slope_fitting(wide) < 0.5


def test_a_batter_cannot_daylight_on_ground_as_steep_as_itself():
    assert max_ground_slope_fitting(SwaleSpec(batter=1.0)) < 1.0
    assert max_ground_slope_fitting(SwaleSpec(batter=1.5)) >= \
        max_ground_slope_fitting(SwaleSpec(batter=1.0))


def test_steeper_ground_costs_width_and_earth():
    widths = [section(SPEC, g)["width_m"] for g in (0.05, 0.25, 0.50, 0.75)]
    cuts = [section(SPEC, g)["cut_m2"] for g in (0.05, 0.25, 0.50, 0.75)]
    assert widths == sorted(widths)
    assert cuts == sorted(cuts)


def test_water_held_is_about_a_third_of_a_cubic_metre_per_metre():
    for g in (0.15, 0.37, 0.55):
        w = section(SPEC, g)["water_m2"]
        assert 0.10 < w < 0.16, (g, w)


def test_stamp_puts_the_levels_on_the_contour_not_on_the_ground():
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 0.5 + 100.0
    line = np.zeros(dem.shape, bool)
    line[10, 4:17] = True
    ur = np.ones(dem.shape, int)          # upslope is +row on this ramp
    uc = np.zeros(dem.shape, int)
    out = stamp(dem, dem[10, 10], line, ur, uc, SPEC, res=1.0)
    lvl = dem[10, 10]
    assert abs(out[11, 10] - (lvl - SPEC.invert_below)) < 1e-9     # cut, upslope
    assert abs(out[9, 10] - (lvl + SPEC.crest_above)) < 1e-9       # bank, downslope
    assert np.allclose(out[11, 5:16], lvl - SPEC.invert_below)     # does not track ground


def test_a_spillway_sits_below_the_crest_not_on_it():
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 0.5 + 100.0
    line = np.zeros(dem.shape, bool); line[10, 4:17] = True
    ur = np.ones(dem.shape, int); uc = np.zeros(dem.shape, int)
    lvl = dem[10, 10]
    out = stamp(dem, lvl, line, ur, uc, SPEC, spillway_cells=[(9, 8)], res=1.0)
    assert abs(out[9, 8] - (lvl + SPEC.crest_above - SPEC.spillway_drop)) < 1e-9
    assert out[9, 8] < out[9, 10]
