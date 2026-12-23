"""Daily pipeline: pull new archive frames + forecasts, re-score, relabel, retrain, predict.

Run by the GoldenHourDaily scheduled task (scripts/install_task.ps1). Each step is
independent: a failure is logged and the next step still runs.
"""
import logging
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from golden_hour.config import DATA_DIR  # noqa: E402
from golden_hour.keepawake import keep_awake  # noqa: E402

PY = sys.executable.replace("pythonw.exe", "python.exe")
since = (date.today() - timedelta(days=10)).isoformat()
STEPS = [
    ["-m", "golden_hour.backfill", "--since", since, "--retry-errors"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "0"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "1"],
    ["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", "2"],
    *[["-m", "golden_hour.weather.gfs", "--start", since, "--lead-days", str(L), "--offset-hours", "-3"]
      for L in (0, 1, 2)],
    ["-m", "golden_hour.weather.smoke", "--start", since],
    ["-m", "golden_hour.sky", "score"],
    ["-m", "golden_hour.label.auto"],
    ["-m", "golden_hour.label.claude", "collect"],
    # new evenings get a haiku label too: only unlabelled ones are sent, collected by tomorrow's run (~1 cent)
    ["-m", "golden_hour.label.claude", "submit", "--n", "300"],
    ["-m", "golden_hour.weather.features"],
    ["-m", "golden_hour.model.train"],
    ["-m", "golden_hour.verify"],
    ["-m", "golden_hour.predict"],
    ["-m", "golden_hour.site"],
]


def publish():
    """Push the refreshed forecast page and metrics so GitHub Pages picks them up."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True)
    git("add", "docs", "reports")
    if git("diff", "--cached", "--quiet").returncode == 0:
        return
    today = date.today()
    git("commit", "-m", f"forecast for {today:%b} {today.day}".lower())
    r = git("push")
    logging.log(logging.INFO if r.returncode == 0 else logging.ERROR, "publish -> %s", r.stderr.strip()[-300:])


logging.basicConfig(filename=DATA_DIR / "daily.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
with keep_awake():
    for step in STEPS:
        r = subprocess.run([PY, *step], cwd=REPO, capture_output=True, text=True)
        level = logging.INFO if r.returncode == 0 else logging.ERROR
        logging.log(level, "%s -> exit %d %s", " ".join(step), r.returncode,
                    (r.stderr or "")[-500:].replace("\n", " | "))
    publish()
