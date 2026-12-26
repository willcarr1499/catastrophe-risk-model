"""Hurricane tracks over county home values: wind felt in each county and the damage it does."""
import gzip
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
EARTH_KM = 6371.0
KNOT = .514444
NO_DAMAGE, HALF = 50, 116  # knots, Emanuel's damage curve
FALL = .6
SIDE_KM, WIND_SD = 100, .08


def to_xyz(lat, lon):
    """Points on a sphere in km, so straight line distance is close to real distance."""
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return EARTH_KM * np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]


def homes():
    h = pd.read_csv(HERE / "data/homes_by_county.csv")
    h["weight"] = h.value_km2 * h.land  # million dollars of homes, 2010
    return h


def read_tracks():
    """National Hurricane Center HURDAT2 file, one row per storm position."""
    rows, sid, name = [], None, None
    for line in gzip.open(HERE / "data/hurdat2.txt.gz", "rt"):
        p = [x.strip() for x in line.split(",")]
        if p[0][:2] in ("AL", "EP", "CP") and len(p) < 6:
            sid, name = p[0], p[1]
        elif len(p) > 7:
            lat = float(p[4][:-1]) * (1 if p[4][-1] == "N" else -1)
            lon = float(p[5][:-1]) * (-1 if p[5][-1] == "W" else 1)
            rows.append((sid, name, p[0] + p[1], p[2], lat, lon, int(p[6])))
    t = pd.DataFrame(rows, columns=["id", "name", "time", "mark", "lat", "lon", "wind"])
    t["time"] = pd.to_datetime(t.time, format="%Y%m%d%H%M")
    return t


def us_hits(track, h, first_year):
    """Storms whose centre came ashore on the mainland US. The file marks landfalls (L) in any country,
    so one counts only when a US county centre is within 60 km of it and damaging wind reached a county around that time."""
    tree, out = cKDTree(to_xyz(h.lat, h.lon)), []
    for sid, g in track[track.time.dt.year >= first_year].groupby("id"):
        land = g[(g.mark == "L") & (g.wind >= 34)]
        if len(land):
            land = land[tree.query(to_xyz(land.lat, land.lon))[0] < 60]
        if not len(land):
            continue
        first = land.sort_values(["wind", "time"], ascending=[False, True]).time.iloc[0]  # the strongest US landfall
        path = hourly(g[(g.time >= first - pd.Timedelta(hours=18)) & (g.time <= first + pd.Timedelta(hours=24))])
        path = path[path.wind >= 34]
        reach = np.clip(20 + (path.wind - 34) * .8, 20, 120) + 15  # km of damaging wind around the centre
        if len(path) and (tree.query(to_xyz(path.lat, path.lon))[0] <= reach).any():
            out.append((sid, g["name"].iloc[0].title()))
    return pd.DataFrame(out, columns=["id", "name"])


def radius_km(wind, lat):
    """Willoughby and others 2006: strong storms are tighter, northern ones wider."""
    return np.clip(46.4 * np.exp(-.0155 * wind * KNOT + .0169 * lat), 8, 120)


def damage(wind):
    v = np.maximum(wind - NO_DAMAGE, 0) / (HALF - NO_DAMAGE)
    return v ** 3 / (1 + v ** 3)


def hourly(track):
    t = track[["time", "lat", "lon", "wind"]].drop_duplicates("time").set_index("time").sort_index()
    t = t[t.wind > 0]
    hours = pd.date_range(t.index[0], t.index[-1], freq="1h")
    return t.reindex(t.index.union(hours)).interpolate("time").loc[hours]


def move(path, km):
    """Shift a path sideways, at right angles to its overall direction."""
    lat0 = path.lat.mean()
    dx = (path.lon.iloc[-1] - path.lon.iloc[0]) * np.cos(np.radians(lat0))
    dy = path.lat.iloc[-1] - path.lat.iloc[0]
    size = np.hypot(dx, dy) or 1
    return path.lat + km / 111 * dx / size, path.lon - km / 111 * dy / size / np.cos(np.radians(path.lat))


def peak_wind(xyz, tree, lat, lon, wind):
    """Strongest wind felt at each county centre."""
    peak = np.zeros(len(xyz))
    keep = np.asarray(wind) >= NO_DAMAGE
    p, w = to_xyz(np.asarray(lat)[keep], np.asarray(lon)[keep]), np.asarray(wind)[keep]
    r = radius_km(w, np.asarray(lat)[keep])
    reach = r * (w / NO_DAMAGE) ** (1 / FALL)
    for q, wi, ri, near in zip(p, w, r, tree.query_ball_point(p, reach) if len(p) else []):
        if near:
            d = np.linalg.norm(xyz[near] - q, axis=1)
            peak[near] = np.maximum(peak[near], wi * np.minimum(1, (ri / np.maximum(d, 1e-6)) ** FALL))
    return peak


def near_us(path, tree):
    """Only the part of a path within about 500 km of a county, to save time."""
    d, _ = tree.query(to_xyz(path.lat, path.lon))
    return path[d < 500]
