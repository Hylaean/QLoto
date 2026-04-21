from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NumberField:
    label: str
    count: int
    minimum: int
    maximum: int
    unique: bool = True
    sort_values: bool = True


@dataclass(frozen=True)
class Game:
    key: str
    title: str
    description: str
    fields: tuple[NumberField, ...]


GAMES: tuple[Game, ...] = (
    Game(
        key="euromillions",
        title="EuroMillions",
        description="5 main numbers from 1-50 plus 2 Lucky Stars from 1-12.",
        fields=(
            NumberField("Main", count=5, minimum=1, maximum=50),
            NumberField("Lucky Stars", count=2, minimum=1, maximum=12),
        ),
    ),
    Game(
        key="swiss-loto",
        title="Swiss Loto",
        description="6 numbers from 1-42, 1 Lucky Number from 1-6, and Replay 0-9.",
        fields=(
            NumberField("Numbers", count=6, minimum=1, maximum=42),
            NumberField("Lucky Number", count=1, minimum=1, maximum=6),
            NumberField("Replay", count=1, minimum=0, maximum=9, unique=False),
        ),
    ),
    Game(
        key="lotto-6aus49",
        title="Lotto 6aus49",
        description="6 numbers from 1-49 plus 1 Superzahl from 0-9.",
        fields=(
            NumberField("Numbers", count=6, minimum=1, maximum=49),
            NumberField("Superzahl", count=1, minimum=0, maximum=9, unique=False),
        ),
    ),
    Game(
        key="powerball",
        title="Powerball",
        description="5 main numbers from 1-69 plus 1 Powerball from 1-26.",
        fields=(
            NumberField("Numbers", count=5, minimum=1, maximum=69),
            NumberField("Powerball", count=1, minimum=1, maximum=26, sort_values=False),
        ),
    ),
)
