"""Replay every US storm since 1900 along its real path and 100 shifted ones. Keeps wind damage by state (an index on 2010 home values)."""
from multiprocessing import Pool
import numpy as np
from scipy.spatial import cKDTree
import tracks as t

REPLAYS = 100
INLAND = .10  # wind lost for every extra hour over land
H = t.homes()
XYZ = t.to_xyz(H.lat, H.lon)
TREE = cKDTree(XYZ)
STATES = sorted(H.state.unique())
CODE = H.state.map({s: i for i, s in enumerate(STATES)}).values
SIZE_KM = np.sqrt(H.land.values / np.pi)
T = t.read_tracks()


def hours_on_land(lat, lon):
    d, i = TREE.query(t.to_xyz(np.asarray(lat), np.asarray(lon)))
    return np.cumsum(d < SIZE_KM[i])


def by_state(lat, lon, wind):
    return np.bincount(CODE, H.weight.values * t.damage(t.peak_wind(XYZ, TREE, lat, lon, wind)), len(STATES))


def replay(sid):
    path = t.near_us(t.hourly(T[T.id == sid]), TREE)
    rng = np.random.default_rng([21, int(sid[4:]), int(sid[2:4])])
    ashore = hours_on_land(path.lat, path.lon)
    out = [by_state(path.lat, path.lon, path.wind)]
    for _ in range(REPLAYS):
        lat, lon = t.move(path, rng.normal(0, t.SIDE_KM))
        calm = (1 - INLAND) ** np.maximum(hours_on_land(lat, lon) - ashore, 0)
        out.append(by_state(lat, lon, path.wind * calm * max(.5, rng.normal(1, t.WIND_SD))))
    return np.array(out, np.float32)


if __name__ == "__main__":
    hits = t.us_hits(T, H, 1900)
    with Pool() as pool:
        lib = np.stack(pool.map(replay, hits.id.tolist(), chunksize=4))
    homes = H.groupby("state").weight.sum().reindex(STATES).values
    np.savez_compressed(t.HERE / "data/tracks_by_state.npz", damage=lib, ids=np.array(hits.id, "U8"), names=np.array(hits.name, "U20"), states=np.array(STATES, "U2"), homes=homes)
    print(f"{len(hits)} storms, {REPLAYS} replays each, {len(STATES)} states")
