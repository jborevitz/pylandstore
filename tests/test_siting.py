"""Tests for contour siting: synthetic geometry for the conventions, Avonside for the numbers."""
import numpy as np, pandas as pd, pathlib, pytest
from pylandstore import (contour_length, saddles, select_levels, stamp_contour, score_levels)

HERE = pathlib.Path(__file__).parent
pytest.importorskip("skimage")


def _plane(ny=120, nx=120, res=1.0, grade=0.20, top=1100.0, seed=0):
    rng = np.random.default_rng(seed)
    z = top - np.arange(ny)[:, None] * res * grade + np.zeros((1, nx))
    return z + rng.normal(0, 0.001, z.shape)


def test_contour_length_on_a_cone():
    """A right cone of grade g: the contour h below the apex is a circle of radius h/g."""
    n = 401; c = 200.0
    yy, xx = np.indices((n, n))
    r = np.hypot(yy - c, xx - c)
    z = 1000.0 - 0.25 * r
    total, _ = contour_length(z, 975.0, res=1.0)
    assert total == pytest.approx(2 * np.pi * 100.0, rel=0.02)


def test_fixed_elevation_does_not_divert_but_a_bank_does():
    """The headline finding: a flat strip is not a barrier, because the steepest
    descent out of a flat cell is still downslope."""
    from pylidarterrain.derive import fill_depressions, flow_dirs
    DY = np.array([-1,-1,-1,0,0,1,1,1]); DX = np.array([-1,0,1,-1,1,-1,0,1])
    base = _plane(); row = 60

    def lateral(d):
        fd = flow_dirs(fill_depressions(d, 1.0), 1.0)
        out = []
        for c0 in range(20, 100):
            r, c = row - 5, c0
            for _ in range(4000):
                k = fd[r, c]
                if k < 0:
                    break
                r, c = r + DY[k], c + DX[k]
                if r > row:
                    break
            out.append(abs(c - c0))
        return float(np.mean(out))   # cells, which equals metres at res = 1 m

    flat = base.copy(); flat[row, :] = base[row, :].mean()
    bank = base.copy(); bank[row, :] += 1.5
    assert lateral(flat) == pytest.approx(0.0, abs=1e-9)
    assert lateral(bank) > 25.0


def test_stamp_contour_is_cut_fill_balanced():
    """Both offsets are referenced to local ground, so the earthwork balances."""
    z = _plane(grade=0.30)
    inside = np.ones(z.shape, bool)
    out, swale, bank = stamp_contour(z, 1095.0, res=1.0, inside=inside, cut=0.30, bank=0.30)
    cut_v = float((z - out)[swale].sum()); fill_v = float((out - z)[bank].sum())
    assert swale.sum() > 50 and bank.sum() > 50
    assert cut_v == pytest.approx(0.30 * swale.sum(), rel=1e-6)
    assert fill_v == pytest.approx(0.30 * bank.sum(), rel=1e-6)
    assert abs(cut_v - fill_v) / cut_v < 0.25


def test_stamp_contour_holds_only_below_the_critical_slope():
    """cut + bank > offset * slope.  At a 1 m offset and 0.6 m of relief that is 60%."""
    for grade, holds in [(0.30, True), (0.90, False)]:
        z = _plane(grade=grade)
        out, swale, bank = stamp_contour(z, 1095.0, res=1.0, inside=np.ones(z.shape, bool))
        invert = out[swale].max()
        lip = out[bank].max()
        assert (invert < lip) == holds


def test_saddles_finds_the_pass_between_two_hills():
    n = 121; yy, xx = np.indices((n, n))
    z = (40 * np.exp(-((yy - 60)**2 + (xx - 30)**2) / 400.0)
         + 40 * np.exp(-((yy - 60)**2 + (xx - 90)**2) / 400.0) + 900.0)
    divide = np.zeros((n, n), bool); divide[60, 20:101] = True
    s = saddles(z, divide, window=15)
    assert len(s) >= 1
    assert min(abs(int(r) - 60) for r, c, _ in s) <= 2
    assert min(abs(int(c) - 60) for r, c, _ in s) <= 4


def test_select_levels_respects_the_separation_band():
    scores = [dict(level=float(v), inside_m=1000.0, saddles=1, creek_branches=1, crossing_ha=1.0)
              for v in (940, 960, 981, 1002, 1040, 1080, 1120, 1160)]
    chosen = select_levels(scores, target_sep_m=40.0, tol_m=10.0)
    gaps = np.diff(chosen)
    assert len(chosen) >= 3
    assert gaps.min() >= 30.0 and gaps.max() <= 50.0


def test_avonside_scores_are_unchanged():
    """Pins the published table: 981, 1002 and 1178.5 are the three that score."""
    df = pd.read_csv(HERE / "avonside_contour_scores.csv")
    row = df.set_index("level")
    assert row.loc[981.0, "on_title_m"] == 1227
    assert row.loc[981.0, "creek_branches"] == 5
    assert row.loc[1178.5, "saddles"] == 5
    assert row.loc[1192.0, "saddles"] == 0 and row.loc[1192.0, "creek_branches"] == 0
    # the manually chosen set violates the 40 m rule in four places:
    # 981->1002 is 21 m, 1002->1060 is 58 m, and the top three are crammed into 20 m
    gaps = np.diff(sorted(df.level.values))
    assert int(((gaps < 30) | (gaps > 50)).sum()) == 4
