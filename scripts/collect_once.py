"""Entry point for the Windows scheduled task (runnable from any working directory)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.argv = [sys.argv[0], "--once"]

from golden_hour.collect import main  # noqa: E402

main()
