"""Settings read from the environment."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel

_WEB = Path(__file__).parents[3] / "web"
_WEB_DIST = _WEB / "dist"

LATEST_DESIGN = 3
"""Earlier designs of the web app are frozen builds in apps/web/designs."""


class Settings(BaseModel):
    database_url: str = "sqlite+aiosqlite:///convosim.db"
    # Slows the fake provider down, so that live updates can be watched without a model.
    fake_delay_s: float = 0.0
    web_dist: Path = _WEB_DIST
    port: int = 8000

    def with_design(self, design: int | None) -> Settings:
        """Serves the given design of the web app, or the configured one if there is no choice."""
        if design is None:
            return self
        dist = _WEB_DIST if design == LATEST_DESIGN else _WEB / "designs" / str(design)
        return self.model_copy(update={"web_dist": dist})

    @classmethod
    def from_env(cls) -> Settings:
        values = {
            "database_url": os.environ.get("CONVOSIM_DATABASE_URL"),
            "fake_delay_s": os.environ.get("CONVOSIM_FAKE_DELAY_S"),
            "web_dist": os.environ.get("CONVOSIM_WEB_DIST"),
            "port": os.environ.get("CONVOSIM_PORT"),
        }
        return cls.model_validate({key: value for key, value in values.items() if value})
