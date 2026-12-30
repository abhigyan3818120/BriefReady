"""WSGI entry point for Gunicorn and managed hosting."""
from app import app

__all__ = ["app"]
