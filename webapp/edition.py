"""Edition switch; AUTOPLAY_EDITION=lite previews the Lite screens without building."""
from __future__ import annotations

import os

# tools/build_lite.py replaces the next line with LITE = True
LITE = os.environ.get("AUTOPLAY_EDITION", "").strip().lower() == "lite"
NAME = "AutoPlay Lite" if LITE else "AutoPlay"
LITE_TABS = ("Control", "Generator", "History")
