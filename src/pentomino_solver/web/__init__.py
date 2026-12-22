"""Local web interface (FastAPI + hand-written HTML/JS, no external dependency in the browser)."""

from .app import create_app

__all__ = ["create_app"]
