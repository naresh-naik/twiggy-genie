"""Entry point that Vercel detects. Other hosts run twiggy.main:app directly."""

from twiggy.main import app

__all__ = ["app"]
