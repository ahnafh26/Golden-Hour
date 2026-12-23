"""Export the newest forecast for the public site (docs/, served by GitHub Pages).

The page itself (docs/index.html, app.js, style.css) is static; this just writes docs/data.json,
which holds the named spots and the grid the page looks your location up in.

    python -m golden_hour.site
"""
from __future__ import annotations

import json

from .config import DATA_DIR, REPO_DIR

FORECAST_DIR = DATA_DIR / "forecast"
DOCS = REPO_DIR / "docs"
TYPICAL = 0.25  # share of evenings the labels call good (haiku labels) - the baseline the page compares against


def latest_forecast() -> dict:
    files = sorted(FORECAST_DIR.glob("*.json"))
    if not files:
        raise SystemExit("no forecast yet - run golden_hour.predict")
    return json.loads(files[-1].read_text())


def export(fc: dict) -> dict:
    nights = []
    for n in fc["nights"]:
        spots = [dict(name=s["name"], lat=s["lat"], lon=s["lon"], p=s["p_good"], sunset=s["sunset_local"])
                 for s in n["spots"] if s["p_good"] is not None]
        grid = dict(n["grid"]) if n.get("grid") else None
        if grid:
            grid.pop("rays", None)   # the side-view profiles go in rays.json, loaded only after a search
        nights.append(dict(date=n["date"], spots=spots, grid=grid))
    return dict(generated=fc["generated"], gfs_run=fc["gfs_run"], typical=TYPICAL, nights=nights)


def export_rays(fc: dict) -> dict:
    return {n["date"]: n["grid"]["rays"] for n in fc["nights"] if n.get("grid", {}).get("rays")}


def main():
    DOCS.mkdir(exist_ok=True)
    fc = latest_forecast()
    out = DOCS / "data.json"
    out.write_text(json.dumps(export(fc), separators=(",", ":")), encoding="utf-8")
    (DOCS / "rays.json").write_text(json.dumps(export_rays(fc), separators=(",", ":")), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")
    print(out, f"{out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
