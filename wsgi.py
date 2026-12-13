"""Root WSGI entrypoint for Vercel deployment."""

import sys
from pathlib import Path

DJANGO_DIR = str(Path(__file__).resolve().parent / "lostnfound")
if DJANGO_DIR not in sys.path:
    sys.path.insert(0, DJANGO_DIR)

from lostnfound.wsgi import application  # noqa: E402,F401
