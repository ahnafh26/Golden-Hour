"""Copy the public HRDPS archive (dynamical.org, from 2026-07-09) into the same cache hrdps.py uses.

Only needed for the backtest, never for the daily forecast; needs `pip install icechunk xarray zarr`.

    python -m golden_hour.weather.hrdps_archive
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import hrdps

log = logging.getLogger("hrdps_archive")
STORE = "https://dynamical-eccc-hrdps.s3.us-west-2.amazonaws.com/eccc-hrdps-forecast/v0.1.0.icechunk"
RUN_HOUR, LEADS = 12, range(8, 16)   # the 12Z run at every hour an evening sunset can fall in


def main():
    import icechunk
    import xarray as xr
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    repo = icechunk.Repository.open(icechunk.http_storage(STORE))
    ds = xr.open_zarr(repo.readonly_session("main").store, chunks=None)
    lat, lon = ds.latitude.values, ds.longitude.values
    rs, cs = hrdps.crop(lat, lon)
    hrdps.save_grid(lat, lon)
    runs = [t for t in ds.init_time.values if t.astype("datetime64[h]").astype(int) % 24 == RUN_HOUR]
    leads = [np.timedelta64(h, "h") for h in LEADS]

    def one(t):
        day = t.astype("datetime64[D]").item()
        if all(hrdps.cache_path(day, RUN_HOUR, h).exists() for h in LEADS):
            return True
        v = ds.total_cloud_cover_atmosphere.sel(init_time=t, lead_time=leads).isel(y=rs, x=cs).values
        for h, a in zip(LEADS, v):
            if np.isfinite(a).all():
                hrdps.save(day, RUN_HOUR, h, a)
        return bool(np.isfinite(v).all())

    with ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(one, runs))
    log.info("%d/%d runs complete", sum(ok), len(ok))


if __name__ == "__main__":
    main()
