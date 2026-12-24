"""Decides who turns up: the mood and the character each person has in one run."""

import random
from collections.abc import Mapping

from convosim.models.scenario import Scenario
from convosim.models.traits import TRAITS, TraitLevels, TraitName

# The middle level is left out. It is unremarkable, so the persona's own text decides.
_BEHAVIOUR: dict[TraitName, dict[int, str]] = {
    "warmth": {
        1: "You are cold today and keep your distance.",
        2: "You are reserved today.",
        4: "You are friendly today.",
        5: "You are warm today, and it shows that you care.",
    },
    "patience": {
        1: "You are short-tempered. You cut people off and want this over with.",
        2: "You are a little impatient and want to get to the point.",
        4: "You are patient.",
        5: "You are very patient. You let people finish and never rush them.",
    },
    "openness": {
        1: "You are set in your ways and defend your position until the case is overwhelming.",
        2: "You take some convincing.",
        4: "You are willing to consider other views.",
        5: "You are open-minded and say so when an argument has changed your view.",
    },
    "directness": {
        1: "You avoid saying no outright. You hint at problems and leave them for others to spot.",
        2: "You put bad news diplomatically.",
        4: "You say what you think.",
        5: "You are blunt and say exactly what you think, even when it stings.",
    },
}


def pick_moods(scenario: Scenario, seed: int) -> dict[str, str]:
    """The mood each participant is in. The same seed always gives the same moods."""
    picked: dict[str, str] = {}
    for position, person in enumerate(scenario.participants()):
        # The editor saves one mood per line, so a blank line arrives here as well.
        if moods := [mood for mood in person.moods if mood.strip()]:
            picked[person.name] = moods[_draw(len(moods), seed, f"mood {position}")]
    return picked


def pick_traits(scenario: Scenario, seed: int) -> dict[str, TraitLevels]:
    """The level of each participant's traits. The same seed always gives the same levels."""
    return {
        person.name: {
            name: trait.low + _draw(trait.high - trait.low + 1, seed, f"{name} {position}")
            for name in TRAITS
            if (trait := person.traits.get(name))
        }
        for position, person in enumerate(scenario.participants())
        if person.traits
    }


def _draw(options: int, seed: int, key: str) -> int:
    """Picks an index below `options`. Every index comes up once in each round of that many seeds.

    The runs of an approach have consecutive seeds, and there may be only five of them. When every
    run drew on its own, the first approach met the best mood four times and the next one once.
    Each `key` has an order of its own, so an edit to one person leaves everyone else as they were.
    """
    turn, place = divmod(seed, options)
    return random.Random(f"{key} {turn}").sample(range(options), options)[place]


def describe_character(levels: Mapping[TraitName, int]) -> str:
    """Puts trait levels into words a model can act on. Empty if nothing stands out."""
    texts = (_BEHAVIOUR[name].get(levels[name]) for name in TRAITS if name in levels)
    return " ".join(text for text in texts if text)
