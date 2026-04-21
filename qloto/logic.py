from __future__ import annotations

from dataclasses import dataclass
import hashlib

from .games import Game, NumberField
from .providers import ProviderResult


@dataclass(frozen=True)
class FieldDraw:
    label: str
    values: tuple[int, ...]


@dataclass(frozen=True)
class GeneratedGrid:
    sequence: int
    fields: tuple[FieldDraw, ...]


class ByteStream:
    def __init__(self, seed: bytes) -> None:
        self._seed = seed
        self._buffer = seed
        self._offset = 0
        self._blocks = 0

    def take(self, size: int) -> bytes:
        while len(self._buffer) - self._offset < size:
            block = hashlib.sha256(self._seed + self._blocks.to_bytes(4, "big")).digest()
            self._buffer += block
            self._blocks += 1
        start = self._offset
        self._offset += size
        result = self._buffer[start : start + size]
        if self._offset >= 4096:
            self._buffer = self._buffer[self._offset:]
            self._offset = 0
        return result

    def randbelow(self, upper_bound: int) -> int:
        if upper_bound <= 0:
            raise ValueError("upper_bound must be positive")

        limit = (1 << 32) - ((1 << 32) % upper_bound)
        while True:
            candidate = int.from_bytes(self.take(4), "big")
            if candidate < limit:
                return candidate % upper_bound


def draw_field(stream: ByteStream, field: NumberField) -> FieldDraw:
    population = list(range(field.minimum, field.maximum + 1))
    if field.unique and field.count > len(population):
        raise ValueError(f"{field.label} requests more unique values than the field allows.")

    values: list[int] = []
    if field.unique:
        available = population[:]
        for _ in range(field.count):
            index = stream.randbelow(len(available))
            values.append(available.pop(index))
    else:
        for _ in range(field.count):
            values.append(field.minimum + stream.randbelow(len(population)))

    if field.sort_values:
        values.sort()
    return FieldDraw(label=field.label, values=tuple(values))


def generate_grids(game: Game, provider_result: ProviderResult, count: int) -> list[GeneratedGrid]:
    stream = ByteStream(provider_result.seed_bytes)
    grids: list[GeneratedGrid] = []
    for sequence in range(1, count + 1):
        fields = tuple(draw_field(stream, field) for field in game.fields)
        grids.append(GeneratedGrid(sequence=sequence, fields=fields))
    return grids
