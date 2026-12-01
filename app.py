"""Vercel entry point for the Kleinschritt FastAPI application.

The deployment platform imports this module and serves the same app that local
development starts through the factory command in the README.
"""
from backend.app.main import create_app

app = create_app()
