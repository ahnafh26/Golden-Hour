"""Build the public forecast page (docs/index.html, served by GitHub Pages) from the newest forecast json.

    python -m golden_hour.site
"""
from __future__ import annotations

import html
import json
from datetime import date

from .config import DATA_DIR, REPO_DIR

FORECAST_DIR = DATA_DIR / "forecast"
DOCS = REPO_DIR / "docs"


def latest_forecast() -> dict:
    files = sorted(FORECAST_DIR.glob("*.json"))
    if not files:
        raise SystemExit("no forecast yet - run golden_hour.predict")
    return json.loads(files[-1].read_text())


def tier(p: float | None) -> tuple[str, str]:
    if p is None:
        return "na", "-"
    # relative to a typical evening (~28% of evenings are "good"), the model rarely goes above ~50%
    if p >= 0.45:
        return "great", "Great"
    if p >= 0.35:
        return "good", "Good"
    if p >= 0.24:
        return "meh", "Average"
    return "poor", "Poor"


def day_name(d: str, i: int) -> str:
    if i == 0 and d == date.today().isoformat():
        return "Tonight"
    dd = date.fromisoformat(d)
    return f"{dd:%A, %b} {dd.day}"


CSS = """
:root{--bg:#fbf7f2;--card:#fff;--ink:#1d1b19;--muted:#6f6760;--line:#eadfd3;
--great:#e8572a;--good:#f2a03d;--meh:#c9b8a6;--poor:#9aa3ad;--na:#ccc}
@media (prefers-color-scheme:dark){:root{--bg:#141210;--card:#1e1b18;--ink:#f3ede6;--muted:#a39a90;--line:#332d27;
--meh:#6d6257;--poor:#4f5862}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:2rem;margin:0 0 4px;letter-spacing:-.02em}.sub{color:var(--muted);margin:0 0 28px}
h2{font-size:1.2rem;margin:32px 0 10px}
.best{background:linear-gradient(135deg,#f6a04d,#e8572a 60%,#8e3b8f);color:#fff;border-radius:16px;padding:20px 22px;
margin-bottom:8px}.best b{font-size:1.4rem;display:block}.best span{opacity:.9}
.row{display:grid;grid-template-columns:1fr auto 92px;gap:12px;align-items:center;background:var(--card);
border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:6px 0}
.row>div{min-width:0}.name{font-weight:600;overflow-wrap:anywhere}.meta{color:var(--muted);font-size:.85rem}
.pct{font-variant-numeric:tabular-nums;font-weight:700;text-align:right}
.pill{border-radius:999px;padding:3px 0;text-align:center;font-size:.85rem;font-weight:600;color:#fff}
.great{background:var(--great)}.good{background:var(--good)}.meh{background:var(--meh)}.poor{background:var(--poor)}
.na{background:var(--na)}
footer{color:var(--muted);font-size:.85rem;margin-top:40px;border-top:1px solid var(--line);padding-top:16px}
a{color:inherit}
"""


def render(fc: dict) -> str:
    out = ["<!doctype html><html lang=en><meta charset=utf-8>",
           "<meta name=viewport content='width=device-width,initial-scale=1'>",
           "<title>Golden Hour - Ontario sunset forecast</title>",
           '<meta name=description content="How good will tonight\'s sunset be? Forecasts for 24 Ontario spots.">',
           f"<style>{CSS}</style><main>",
           "<h1>Golden Hour</h1>",
           "<p class=sub>How good will the sunset be? Forecast for Ontario, updated every morning. "
           "A typical evening has about a 28% chance of a good sunset.</p>"]
    for i, n in enumerate(fc["nights"]):
        spots = n["spots"]
        out.append(f"<h2>{html.escape(day_name(n['date'], i))}</h2>")
        if spots and spots[0]["p_good"] is not None:
            b = spots[0]
            out.append(f"<div class=best><span>Best bet</span><b>{html.escape(b['name'])}</b>"
                       f"<span>{b['p_good']:.0%} chance of a good one, sunset {b['sunset_local']}</span></div>")
        for s in spots:
            cls, word = tier(s["p_good"])
            pct = "" if s["p_good"] is None else f"{s['p_good']:.0%}"
            out.append(f"<div class=row><div><div class=name>{html.escape(s['name'])}</div>"
                       f"<div class=meta>sunset {s['sunset_local']} &middot; high/mid cloud {s['high_mid_cloud']}% "
                       f"&middot; low cloud toward sun {s['low_cloud_horizon']}%</div></div>"
                       f"<div class=pct>{pct}</div><div class='pill {cls}'>{word}</div></div>")
    out.append(f"<footer>GFS run {html.escape(fc['gfs_run'])} &middot; generated {html.escape(fc['generated'])} UTC. "
               "Trained on ~15k evenings of webcam footage around the Great Lakes, scored against the weather "
               "forecast for that evening. A good sunset needs high/mid cloud to light up and a clear gap toward "
               "the sun. <a href='https://github.com/ahnafh26/Golden-Hour'>Code</a></footer></main></html>")
    return "".join(out)


def main():
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(render(latest_forecast()), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")
    print(DOCS / "index.html")


if __name__ == "__main__":
    main()
