"""Conventional entrypoint: ``uvicorn main:app``.

The implementation lives in ``main_backup.py`` for backwards compatibility.
"""

from main_backup import app

__all__ = ["app"]
