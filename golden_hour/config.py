"""Paths and shared settings.

Images and weather grids are large, so they live outside the repo (and outside
OneDrive). Override with the GOLDEN_HOUR_DATA environment variable.
"""
import os
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """KEY=value lines from the repo's .env (gitignored) into the environment; real env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        val = val.strip().strip('"').strip("'")
        if val and not os.environ.get(key.strip()):
            os.environ[key.strip()] = val


_load_dotenv(REPO_DIR / ".env")
DATA_DIR = Path(os.environ.get("GOLDEN_HOUR_DATA", Path.home() / "golden-hour-data"))
FRAMES_DIR = DATA_DIR / "frames"          # frames/<camera_id>/<local_date>/<HHMM>Z.jpg
WEATHER_DIR = DATA_DIR / "weather"        # cached forecast extracts
INDEX_DB = DATA_DIR / "golden_hour.sqlite"
CAMERAS_FILE = REPO_DIR / "cameras.yaml"

# Window of frames kept around each sunset
WINDOW_BEFORE_MIN = 30
WINDOW_AFTER_MIN = 40

USER_AGENT = "Mozilla/5.0 (GoldenHour sunset research; +https://github.com/ahnafh26/Golden-Hour)"

for _d in (DATA_DIR, FRAMES_DIR, WEATHER_DIR):
    _d.mkdir(parents=True, exist_ok=True)
