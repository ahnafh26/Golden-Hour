# Golden Hour

Predict how good tonight's sunset will be across Ontario.

**Forecast:** https://ahnafh26.github.io/Golden-Hour/

## How it works

1. **Cameras → labels.** Public webcams that face the sunset (ski hills, Great Lakes lighthouses, a research
   farm tower) have years of archived frames. Each sunset is scored from those frames.
2. **Forecast → features.** For every camera-evening we pull the NOAA GFS cloud forecast (low / mid / high
   layers) issued hours to days before, sampled along a ray toward the setting sun out to 700 km. Sunsets
   light up when there is high/mid cloud overhead *and* a clear gap near the horizon for light to get under it.
3. **Model.** A tree ensemble learns forecast features → sunset score, and is compared against a coin flip and
   a hand-written rule.
4. **Prediction.** Each day, run the latest forecast through the model for spots across Ontario.

## Layout

| Path | What |
|---|---|
| `cameras.yaml` | Camera registry (location, facing, archive dates, source) |
| `golden_hour/sun.py` | Sunset time / azimuth / solar elevation |
| `golden_hour/sources/` | Adapters for each archive (Skaping, NOAA GLERL, PhenoCam, direct JPEG) |
| `golden_hour/backfill.py` | Download historical frames around each sunset |
| `golden_hour/collect.py` | Collect frames live every evening |
| `golden_hour/sky.py` | Frame quality gate + sky crop toward the sun |
| `golden_hour/weather/` | GFS download and sun-ray feature extraction |
| `golden_hour/label/` | Hand-labelling UI and Claude auto-labeller |
| `golden_hour/model/` | Rule baseline and trained model |

Data (frames, forecasts, index) lives in `~/golden-hour-data` (override with `GOLDEN_HOUR_DATA`), never in the repo.

## Setup

```bash
python -m venv ~/golden-hour-data/.venv
~/golden-hour-data/.venv/Scripts/python -m pip install -r requirements.txt   # Windows
```

See [PROGRESS.md](PROGRESS.md) for build status and next steps.
