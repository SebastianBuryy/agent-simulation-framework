"""Settings read from the environment."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel

_WEB_DIST = Path(__file__).parents[3] / "web" / "dist"


class Settings(BaseModel):
    database_url: str = "sqlite+aiosqlite:///convosim.db"
    # Slows the fake provider down, so that live updates can be watched without a model.
    fake_delay_s: float = 0.0
    web_dist: Path = _WEB_DIST
    port: int = 8000

    @classmethod
    def from_env(cls) -> Settings:
        values = {
            "database_url": os.environ.get("CONVOSIM_DATABASE_URL"),
            "fake_delay_s": os.environ.get("CONVOSIM_FAKE_DELAY_S"),
            "web_dist": os.environ.get("CONVOSIM_WEB_DIST"),
            "port": os.environ.get("CONVOSIM_PORT"),
        }
        return cls.model_validate({key: value for key, value in values.items() if value})
