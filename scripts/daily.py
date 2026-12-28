"""Daily pipeline: pull new archive frames + forecasts, re-score, relabel, retrain, predict.

Run by the GoldenHourDaily scheduled task (scripts/install_task.ps1). Each step is
independent: a failure is logged and the next step still runs.
"""
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from golden_hour.config import DATA_DIR  # noqa: E402
from golden_hour.joblock import pipeline_lock  # noqa: E402
from golden_hour.keepawake import keep_awake  # noqa: E402
from golden_hour.publish import publish, run_step  # noqa: E402

PY = sys.executable.replace("pythonw.exe", "python.exe")
since = (date.today() - timedelta(days=10)).isoformat()
STEPS = [
    ["-m", "golden_hour.backfill", "--since", since, "--retry-errors"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "0"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "1"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "2"],
    # hours either side of the network valid time, so features use each camera's own sunset (features.TIME_OFFSETS)
    *[["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", str(L), "--offset-hours", str(o)]
      for L in (0, 1, 2) for o in (-3, -1, 1)],
    # hrrr 3 km near field (same day + next day), same hours around sunset as gfs
    *[["-m", "golden_hour.weather.hrrr", "--start", since, "--lead-days", str(L), "--offset-hours", str(o)]
      for L in (0, 1) for o in (0, -1, 1)],
    ["-m", "golden_hour.weather.smoke", "--start", since],
    ["-m", "golden_hour.sky", "score"],
    ["-m", "golden_hour.label.auto"],
    ["-m", "golden_hour.label.claude", "collect"],
    # new evenings get a haiku label too: only unlabelled ones are sent, collected by tomorrow's run (~1 cent)
    ["-m", "golden_hour.label.claude", "submit", "--n", "300"],
    ["-m", "golden_hour.weather.features"],
    ["-m", "golden_hour.model.train"],
    ["-m", "golden_hour.nowcast", "train"],   # fetches the new evenings' satellite scans first
    ["-m", "golden_hour.cloud", "send"],      # goes live only if the worker's own checks pass
    ["-m", "golden_hour.cloud", "pull"],      # the live forecasts, to score them
    ["-m", "golden_hour.verify"],
    ["-m", "golden_hour.predict"],
    ["-m", "golden_hour.sunsethue", "report"],
    ["-m", "golden_hour.site"],
]


logging.basicConfig(filename=DATA_DIR / "daily.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
def main() -> int:
    logging.info("Daily pipeline starting")
    failed = False
    try:
        with pipeline_lock(wait=True), keep_awake():
            for step in STEPS:
                r = run_step(PY, step)
                failed |= r.returncode != 0
                level = logging.INFO if r.returncode == 0 else logging.ERROR
                logging.log(level, "%s -> exit %d %s", " ".join(step), r.returncode,
                            (r.stderr or "")[-500:].replace("\n", " | "))
            if r.returncode == 0:
                publish()
    except Exception:
        logging.exception("Daily pipeline stopped")
        return 1
    logging.info("Daily pipeline finished with status %d", int(failed))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
