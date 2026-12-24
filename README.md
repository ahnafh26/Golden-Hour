# Golden Hour

**How good will tonight's sunset be, where you are in Ontario?**

Type an address or neighbourhood and Golden Hour gives the chance of a sunset worth photographing for
tonight, tomorrow and the day after, along with how much to trust that forecast and the cloud behind it.

**→ [ahnafh26.github.io/Golden-Hour](https://ahnafh26.github.io/Golden-Hour/)**

![Forecast page for Barrie: a 3% chance tonight, higher confidence, sunset 4:42 pm, and the cloud layers behind it](notes/screenshots/after-desktop-top.png)

## Why

Weather apps give cloud cover as one number. A sunset depends on *which* clouds are *where*. High and mid
cloud overhead catches the colour. A clear gap toward the horizon lets the light reach it. Low cloud in the
west blocks everything. Most sunset apps score this with a hand-written rule and never say how often they're
right. Golden Hour learns the pattern from years of real sunsets seen by webcams, and publishes how
accurate it actually is.

## How it works

```mermaid
flowchart LR
  A[Webcams facing sunset<br/>years of archived frames] --> B[Label each evening<br/>good / not good]
  C[NOAA GFS 25 km + HRRR 3 km<br/>cloud forecasts issued 0-2 days before] --> D[Sample cloud along a ray<br/>toward the setting sun, 0-700 km]
  B --> E[Tree ensemble<br/>+ probability calibration]
  D --> E
  E --> F[Forecast grid over Ontario<br/>published daily to this site]
```

1. **Cameras.** Sixteen public webcams that face the sunset: ski hills, Great Lakes lighthouses and a research
   farm tower in Ontario, Quebec, Michigan and Ohio. The pipeline downloads frames around each sunset going back
   to 2021 and keeps collecting new evenings live.
2. **Labels.** Each evening is graded from its frames by Claude Haiku against a fixed rubric, with a colour-based
   score as a fallback. A separate set of hand-rated evenings is held back for testing and never trained on.
   Evenings where the camera missed the sunset window are left out instead of being counted as bad sunsets.
3. **Weather features.** For every camera-evening the low, mid and high cloud forecast is sampled along the
   compass direction of that place's own sunset, timed to its own sunset. That gives cloud overhead, the gap at
   the horizon and cloud further out. HRRR (3 km) adds a sharper first 150 km where it covers. Wildfire smoke
   (NOAA HMS) and open water toward the sunset are also features.
4. **Model.** A random forest and gradient-boosted trees are averaged, then calibrated, so that "30%" really
   means good about 30% of the time.
5. **Forecast.** Every day the newest weather runs through the model on a grid over Ontario. The grid is
   ~5 km across southern Ontario where HRRR covers it and ~25 km elsewhere. The site is static: two JSON files
   are validated and replaced atomically, and the page warns if the forecast is more than 30 hours old.

## How accurate is it?

All numbers come from evenings the model never saw during training. The brackets are 95% intervals from a
bootstrap over (site, week) blocks. Full report: [reports/evaluation.md](reports/evaluation.md).

| Forecast for | ROC-AUC (0.5 = coin flip) | Brier skill vs. always guessing the average |
|---|---|---|
| tonight | **0.75** [0.74, 0.76] | 13.6% |
| tomorrow | **0.73** [0.71, 0.74] | 11.5% |
| in 2 days | **0.70** [0.68, 0.71] | 8.5% |

- **Testing on future evenings only.** The model is trained on the past and tested on later quarters, with a
  7-day gap in between.
- **Testing on places it hasn't seen.** Whole cameras are left out of training and tested on. The score is 0.75
  for tonight. On unseen cameras *and* future dates together, the hardest test, it is 0.71 [0.69, 0.74].
- **Calibrated.** From about 25% upward, the forecast percentage matches how often those evenings were good to
  within a point. Below that it runs 3–4 points high.
- **Hand-rated check.** On 83 evenings one person rated by hand, which were never used in training, the
  ROC-AUC is 0.81. That's a small sample with one rater, so it's a sanity check, not a headline number.
- **Baselines.** A hand-written cloud rule scores 0.61 on the same evenings.

An earlier version reported 0.72. That number was inflated because nearby cameras appeared in both the
training and the test data. It was replaced once the testing was fixed.

### Limits

- **Your exact view isn't modelled.** Trees, buildings and hills between you and the sunset are unknown.
- **The weather grid isn't street-level.** The forecast covers a ~5 km (south) or ~25 km (north) area, not your
  exact spot. The page says which one it is using.
- **The far north is coarser.** HRRR ends around 52.6°N, so places like Sandy Lake and Fort Severn use the
  25 km GFS data only.
- **The training cameras face open sky**, often over water. Performance in a dense city is not directly
  measured.
- **Summer is the hardest season** (ROC-AUC 0.69, against 0.75–0.78 in other seasons).

## Data and credits

| What | Source |
|---|---|
| Webcam archives | [Skaping](https://www.skaping.com/), [NOAA GLERL](https://www.glerl.noaa.gov/) lighthouse cameras, [PhenoCam](https://phenocam.nau.edu/) (AAFC Ottawa) |
| Cloud forecasts | [NOAA GFS 0.25°](https://registry.opendata.aws/noaa-gfs-bdp-pds/) and [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) via the AWS Open Data archive |
| Wildfire smoke | [NOAA Hazard Mapping System](https://www.ospo.noaa.gov/products/land/hms.html) |
| Lakes | [Natural Earth](https://www.naturalearthdata.com/) 1:10m |
| Address search | [Photon](https://photon.komoot.io/) (OpenStreetMap data) and [Open-Meteo](https://open-meteo.com/) geocoding |
| Map | [Leaflet](https://leafletjs.com/) with © OpenStreetMap contributors |
| Labels | Claude Haiku (Anthropic) plus hand ratings |

## Run it yourself

Requires Python 3.11+. Data (frames, forecasts, models; tens of GB with the full archive) lives outside the
repo in `~/golden-hour-data`, or wherever `GOLDEN_HOUR_DATA` points.

```bash
python -m venv ~/golden-hour-data/.venv
~/golden-hour-data/.venv/Scripts/python -m pip install -r requirements.txt -r requirements-dev.txt   # Windows path
```

Claude labelling needs `ANTHROPIC_API_KEY` in a `.env` file (gitignored). Without it, the colour-based labels
are used.

```bash
python -m golden_hour.backfill               # download archived frames around each sunset
python -m golden_hour.weather.gfs            # GFS cloud forecasts for those evenings (also: weather.hrrr, weather.smoke)
python -m golden_hour.label.auto             # colour-based labels (label.claude for rubric labels)
python -m golden_hour.weather.features       # build features
python -m golden_hour.model.train            # train + calibrate
python -m golden_hour.model.evaluate         # write reports/evaluation.md
python -m golden_hour.predict                # forecast the next three evenings
python -m golden_hour.site                   # validate and export docs/data.json
python -m pytest -q                          # tests
```

On Windows, `scripts/install_task.ps1` schedules everything: a collector every 3 minutes, a daily
retrain-and-publish at 10:47, and forecast refreshes at 06:20, 12:40 and 15:10. The daily job and a refresh
never run at the same time.

## Project layout

| Path | What |
|---|---|
| `cameras.yaml` | Camera registry: location, facing, archive dates, source |
| `golden_hour/sources/` | One adapter per webcam archive |
| `golden_hour/backfill.py`, `collect.py` | Download archived frames; collect new evenings live |
| `golden_hour/sky.py` | Frame quality checks and the sky crop toward the sun |
| `golden_hour/label/` | Claude rubric labeller, colour labels, hand-rating sheets, rater agreement, frame coverage |
| `golden_hour/weather/` | GFS, HRRR, smoke and lake data; sun-ray feature extraction |
| `golden_hour/model/` | Training, calibration and the evaluation report |
| `golden_hour/predict.py`, `site.py` | Forecast grid; validated, atomic export for the site |
| `golden_hour/verify.py` | Scores published forecasts against what the cameras saw |
| `docs/` | The static site (GitHub Pages) |
| `reports/` | Evaluation report, metrics and the version manifest |
| `notes/` | Plan, findings, research notes and before/after screenshots |
| `tests/` | Pytest suite |

## Status

The forecast is live and updates every day. Remaining work: more hand-rated evenings across seasons and a
second rater, to measure how much people disagree about what counts as a good sunset. See
[PROGRESS.md](PROGRESS.md) and [notes/plan.md](notes/plan.md).
