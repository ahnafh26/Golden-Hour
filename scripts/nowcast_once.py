"""Last-hour satellite update: run by the GoldenHourNowcast task every 20 min in the afternoon and evening.

Does nothing until some place's sunset is an hour away. If another pipeline job is running it skips this turn;
the next one is 20 minutes later. A failure leaves the regular forecast on the page.
"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from golden_hour import nowcast  # noqa: E402
from golden_hour.config import DATA_DIR  # noqa: E402
from golden_hour.joblock import Busy, pipeline_lock  # noqa: E402
from golden_hour.keepawake import keep_awake  # noqa: E402
from golden_hour.publish import publish  # noqa: E402

logging.basicConfig(filename=DATA_DIR / "nowcast.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
try:
    with pipeline_lock(wait=False), keep_awake():
        if nowcast.run():
            publish("satellite update")
except Busy:
    logging.info("another job is running, skipping this turn")
except Exception:
    logging.exception("nowcast failed, the regular forecast stays up")
    sys.exit(1)
