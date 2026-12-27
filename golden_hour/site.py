"""Export the newest forecast for the public site (docs/, served by GitHub Pages).

Writes docs/data.json (spots + the grid the page looks a location up in) and docs/rays.json (cloud profiles
along each point's sunward ray, loaded only after a search). Both carry the same version id, are checked
before writing, and are replaced atomically - if validation fails the last good pair stays published and
the page keeps showing it with its real timestamp.

    python -m golden_hour.site
"""
from __future__ import annotations

import base64
import json
import os
from datetime import datetime

from .config import DATA_DIR, REPO_DIR

FORECAST_DIR = DATA_DIR / "forecast"
DOCS = REPO_DIR / "docs"
TYPICAL = 0.25  # share of evenings the labels call good (haiku labels) - the baseline the page compares against
NIGHT_META = ("lead_hours", "train_lead_hours", "model_lead", "model_version", "valid_times", "smoke", "hrrr", "hrdps", "coverage")


class InvalidForecast(ValueError):
    pass


def latest_forecast() -> dict:
    files = sorted(FORECAST_DIR.glob("*.json"))
    if not files:
        raise SystemExit("no forecast yet - run golden_hour.predict")
    return json.loads(files[-1].read_text())


def version_id(fc: dict) -> str:
    issued = datetime.fromisoformat(fc.get("issued") or fc["generated"])
    run = fc.get("run") or fc.get("gfs_run", "")
    return f"{issued:%Y%m%dT%H%MZ}-run{str(run)[:13].replace('-', '').replace('T', '').replace(' ', '')}"


def export(fc: dict) -> dict:
    nights = []
    for n in fc["nights"]:
        spots = [dict(name=s["name"], lat=s["lat"], lon=s["lon"], p=s["p_good"], sunset=s["sunset_local"])
                 for s in n["spots"] if s["p_good"] is not None]
        grid = dict(n["grid"]) if n.get("grid") else None
        if grid:
            grid.pop("rays", None)
        nights.append(dict(date=n["date"], spots=spots, grid=grid, fine=n.get("fine"), **{k: n[k] for k in NIGHT_META if k in n}))
    return dict(version=version_id(fc), generated=fc["generated"], issued=fc.get("issued", fc["generated"]),
                gfs_run=fc["gfs_run"], source=fc.get("source", "NOAA GFS 0.25 deg"),
                feature_version=fc.get("feature_version"), typical=TYPICAL,
                resolution_km=25, nights=nights)


def export_rays(fc: dict) -> dict:
    return {"version": version_id(fc),
            "nights": {n["date"]: n["grid"]["rays"] for n in fc["nights"] if n.get("grid", {}).get("rays")}}


def validate(data: dict, rays: dict):
    """Refuse to publish anything the page can't use."""
    if data["version"] != rays["version"]:
        raise InvalidForecast("data/rays version mismatch")
    if not data["nights"]:
        raise InvalidForecast("no nights")
    for n in data["nights"]:
        g = n.get("grid")
        if not g:
            raise InvalidForecast(f"{n['date']}: no grid")
        cells = g["nlat"] * g["nlon"]
        for k in ("p", "high_mid", "low_sun", "low_over", "smoke") + tuple(k for k in ("spread_q", "water", "ca_q") if k in g):
            if len(g[k]) != cells:
                raise InvalidForecast(f"{n['date']}: {k} has {len(g[k])} cells, expected {cells}")
        if not any(v >= 0 for v in g["p"]):
            raise InvalidForecast(f"{n['date']}: no forecastable points")
        fg = n.get("fine")
        if fg:
            fc = fg["nlat"] * fg["nlon"]
            if any(len(fg[k]) != fc for k in ("p", "high_mid", "low_sun", "low_over", "smoke", "water")):
                raise InvalidForecast(f"{n['date']}: fine grid has the wrong size")
        r = rays["nights"].get(n["date"])
        if r is None:
            raise InvalidForecast(f"{n['date']}: no ray profiles")
        for k in ("L", "M", "H"):
            if len(base64.b64decode(r[k])) != cells * len(r["dist"]):
                raise InvalidForecast(f"{n['date']}: ray {k} has the wrong length")


def _atomic_write(path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def publish(fc: dict, docs=DOCS) -> dict:
    data, rays = export(fc), export_rays(fc)
    validate(data, rays)
    docs.mkdir(exist_ok=True)
    # rays first: the page only uses rays whose version matches data.json, so a reader never mixes them
    _atomic_write(docs / "rays.json", json.dumps(rays, separators=(",", ":")))
    _atomic_write(docs / "data.json", json.dumps(data, separators=(",", ":")))
    (docs / ".nojekyll").write_text("")
    return data


def main():
    try:
        data = publish(latest_forecast())
    except InvalidForecast as e:
        raise SystemExit(f"not publishing, keeping the previous forecast: {e}")
    print(DOCS / "data.json", data["version"], f"{(DOCS / 'data.json').stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
