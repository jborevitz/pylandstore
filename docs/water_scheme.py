"""Eva's pond at P981: dam storage and catchment, and the water scheme figure.

    python docs/water_scheme.py --repos <folder holding the three repos> [--out FILE]

Reads the 2018 LiDAR clip in pylidarterrain and the creek profile in pychannelform.
Storage is `flood_storage` behind a 5 m wall on the creek bed, masked to the wall's
own catchment. The same steps at the P962 pump site return the 1008 m3 published
before Eva's pond was moved to P981.
"""
import argparse
import importlib.util
import pathlib
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

P981 = (654656, 5966384)            # Eva's pond, as in the trails and the 3D viewer
BELOW_THIRD_CREEK = (654665.5, 5966378.5)   # about 10 m down the creek
P962 = (654780, 5966444)            # pump site, the old position of the pond
DAM_M = 5.0
RES = 3.0


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ponds_from_lidar(repos):
    """Bed level, storage and catchment of a 5 m dam at each site."""
    sys.path.insert(0, str(repos / "pylidarterrain"))
    from pylidarterrain import Grid, build_dem, fill_voids, fill_depressions, flow_dirs
    delineate = _load(repos / "pychannelform/pychannelform/network.py").delineate
    flood_storage = _load(repos / "pylandstore/pylandstore/ponds.py").flood_storage

    # cell edges of the published 3 m block (652000 E, 5968000 N), cropped to the clip
    grid = Grid(653350, 5965603, 655900, 5967148, RES)
    clip = repos / "pylidarterrain/data/point_clouds/avonside_Berridale201802_ELVIS_clip.laz"
    dem = fill_voids(build_dem(str(clip), grid)[0])
    dirs = flow_dirs(fill_depressions(dem, RES), RES)
    out = {}
    for name, (e, n) in dict(P981=P981, below_third_creek=BELOW_THIRD_CREEK, P962=P962).items():
        r, c = (int(v) for v in grid.rowcol(e, n))
        mask = delineate(dirs, r, c)
        _, storage, _ = flood_storage(dem, r, c, dem[r, c] + DAM_M, mask)
        cut = bool(mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any())
        out[name] = dict(elev_m=float(dem[r, c]), storage_m3=storage * RES ** 2,
                         catchment_ha=float(mask.sum() * RES ** 2 / 1e4),
                         catchment_cut_by_clip=cut)
    return out


def draw(profile, scheme, out):
    """The scheme on the long profile. Every storage number comes from the table."""
    pond, tank, point, bench = (scheme.iloc[i] for i in range(4))
    x, z = profile.dist_m.values, profile.elev_m_ahd.values
    # the profile passes P981 at the first cell carrying both upper creeks
    x_pond = x[np.argmax(profile.upslope_ha.values > 40)]
    green, red, gold, blue = "#1b9e77", "#d62728", "#e6ab02", "#2b8cbe"

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12,
                         "axes.labelsize": 11, "xtick.labelsize": 10, "ytick.labelsize": 10})
    fig, ax = plt.subplots(figsize=(9.4, 5.4))
    ax.axvspan(700, x[-1], color="#e4f0f7", lw=0, zorder=0)
    ax.plot(x, z, color="0.27", lw=3, zorder=2)
    ax.text(120, 1085, "Jacob's Creek bed", color="0.27", ha="center")
    ax.annotate("", (222, 1127), (165, 1093), arrowprops=dict(arrowstyle="-", color="0.27", lw=.8))
    for row, colour, name in ((bench, green, "main bench"), (point, red, "your point")):
        grade = row.structure.split(", ")[-1]
        ax.axhline(row.elev_m_ahd, color=colour, ls=":", lw=1.4, zorder=1)
        ax.text(690, row.elev_m_ahd + 3, f"{name}  {row.elev_m_ahd:.0f} m, "
                f"{row.storage_m3:.0f} m³ at 3 m ({grade})", color=colour, ha="right", va="bottom")

    ax.annotate("", (708, tank.elev_m_ahd + 3), (524, 1006),
                arrowprops=dict(arrowstyle="-|>", color=gold, lw=2), zorder=3)
    ax.text(628, 1013, "gravity, 31 m fall", color="#8a6700", ha="center")
    ax.annotate("", (770, 1172), (712, 982), zorder=3,
                arrowprops=dict(arrowstyle="-|>", color=green, lw=2, connectionstyle="arc3,rad=0.18"))
    ax.text(735, 1070, "solar lift 201 m\n1.095 kWh m⁻³", color=green, ha="right", va="center")

    lead = dict(arrowstyle="-", color="black", lw=.9)
    ax.plot(524, 1007.7, "^", ms=13, mfc="#fdd835", mec="black", zorder=5)
    ax.annotate("creek intake  1007.7 m\n11.4 ha above", (518, 1004), (395, 985),
                ha="center", va="top", arrowprops=lead)
    ax.plot(708, tank.elev_m_ahd, "s", ms=12, mfc=gold, mec="black", zorder=5)
    ax.annotate(f"low tank  {tank.elev_m_ahd} m\ngravity-fed buffer\n35% grade, "
                f"{tank.storage_m3:.0f} m³ at 3 m", (711, 971), (668, 947),
                ha="left", va="top", arrowprops=lead)
    ax.plot(x_pond, pond.elev_m_ahd, "o", ms=13, mfc=blue, mec="black", zorder=6)
    ax.annotate(f"Eva's pond (P981)  {pond.elev_m_ahd} m\n5 m dam → {pond.storage_m3:.0f} m³\n"
                f"{pond.catchment_ha} ha catchment", (x_pond - 3, pond.elev_m_ahd - 5), (515, 947),
                ha="center", va="top", arrowprops=lead)

    ax.set(xlim=(-20, 920), ylim=(900, 1205), xlabel="distance down Jacob's Creek (m)",
           ylabel="elevation (m AHD)")
    ax.set_title("Storage in series: gravity to the buffer, then one solar lift to the top", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    return fig


def main(repos, out):
    here = repos / "pylandstore"
    sites = ponds_from_lidar(repos)
    for name, s in sites.items():
        print(name, {k: round(v, 2) for k, v in s.items()})
    scheme = pd.read_csv(here / "tests/water_scheme_summary.csv")
    pond, new = scheme.iloc[0], sites["P981"]
    assert (pond.elev_m_ahd, pond.storage_m3, pond.catchment_ha) == (
        round(new["elev_m"], 1), round(new["storage_m3"]), round(new["catchment_ha"], 1)), \
        "Eva's pond in the table does not match the LiDAR"
    profile = pd.read_csv(repos / "pychannelform/tests/jacobs_creek_profile.csv")
    return draw(profile, scheme, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve().parents[2])
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path(__file__).with_name("water_scheme.png"))
    a = ap.parse_args()
    main(a.repos, a.out)
