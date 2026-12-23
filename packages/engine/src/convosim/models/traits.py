"""Character traits. Each has a range, and every run draws a new level from it."""

from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

TraitName = Literal["warmth", "patience", "openness", "directness"]
TRAITS: tuple[TraitName, ...] = get_args(TraitName)
LOWEST_LEVEL = 1
HIGHEST_LEVEL = 5

type TraitLevels = dict[TraitName, int]


class TraitRange(BaseModel):
    """The levels a trait can take, from 1 (little of it) to 5 (a lot)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    low: int = Field(ge=LOWEST_LEVEL, le=HIGHEST_LEVEL)
    high: int = Field(ge=LOWEST_LEVEL, le=HIGHEST_LEVEL)

    @model_validator(mode="after")
    def _check_order(self) -> Self:
        if self.low > self.high:
            raise ValueError("a trait's low must not be above its high")
        return self

    @property
    def varies(self) -> bool:
        return self.low < self.high

    @classmethod
    def around(cls, level: int) -> Self:
        """A range that allows one level more or less."""
        return cls(low=max(LOWEST_LEVEL, level - 1), high=min(HIGHEST_LEVEL, level + 1))
