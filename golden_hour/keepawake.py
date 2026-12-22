"""Ask Windows not to idle-sleep while a long job runs (no effect elsewhere, and a closed lid still sleeps)."""
import contextlib
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


@contextlib.contextmanager
def keep_awake():
    k32 = None
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    try:
        yield
    finally:
        if k32 is not None:
            k32.SetThreadExecutionState(ES_CONTINUOUS)
