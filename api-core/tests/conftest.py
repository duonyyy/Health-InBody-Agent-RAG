"""Core tests require installed Core and shared packages only."""
import os

os.environ.setdefault("DATABASE_URL", "sqlite://")
