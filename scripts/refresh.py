"""Forecast refresh: new weather run -> predict -> validate -> publish. No downloads of history, no retraining.

Run a few times a day by the GoldenHourRefresh task, timed after GFS runs are published (~4-5 h after
00/06/12/18Z), so the page picks up the newest weather before sunset. If prediction or validation fails,
the previous forecast stays published with its real timestamp (site.py refuses bad output).
"""
import logging
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from golden_hour.config import DATA_DIR  # noqa: E402
from golden_hour.joblock import Busy, pipeline_lock  # noqa: E402
from golden_hour.keepawake import keep_awake  # noqa: E402
from golden_hour.publish import publish, run_step  # noqa: E402

PY = sys.executable.replace("pythonw.exe", "python.exe")
logging.basicConfig(filename=DATA_DIR / "refresh.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
try:
    lock = pipeline_lock(wait=False)
    lock.__enter__()   # held until this process exits
except Busy:
    logging.info("daily job is running, skipping this refresh (it publishes its own forecast)")
    sys.exit(0)
with keep_awake():
    ok = True
    for step in (["-m", "golden_hour.predict"], ["-m", "golden_hour.site"]):
        r = run_step(PY, step)
        logging.log(logging.INFO if r.returncode == 0 else logging.ERROR, "%s -> exit %d %s", " ".join(step),
                    r.returncode, (r.stderr or "")[-400:].replace("\n", " | "))
        if r.returncode != 0:
            ok = False
            break
    if ok:
        publish("refresh forecast")
