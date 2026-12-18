"""Offline scientific figures for the completed synthetic Red-Team study."""

import os
import tempfile
from pathlib import Path

_matplotlib_config = Path(tempfile.gettempdir()) / "twinlab-red-team-matplotlib"
_matplotlib_config.mkdir(parents=True, exist_ok=True)
os.environ["MPLCONFIGDIR"] = str(_matplotlib_config)
os.environ["MPLBACKEND"] = "Agg"
