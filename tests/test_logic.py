from __future__ import annotations

import unittest

from qloto.games import GAMES
from qloto.logic import ByteStream, draw_field, generate_grids
from qloto.providers import ProviderResult


class ByteStreamTests(unittest.TestCase):
    def test_randbelow_stays_in_range(self) -> None:
        stream = ByteStream(b"seed")
        values = [stream.randbelow(7) for _ in range(200)]
        self.assertTrue(all(0 <= value < 7 for value in values))

    def test_unique_field_respects_population(self) -> None:
        game = GAMES[0]
        field = game.fields[0]
        draw = draw_field(ByteStream(b"abc"), field)
        self.assertEqual(len(draw.values), len(set(draw.values)))
        self.assertEqual(len(draw.values), field.count)

    def test_generate_grids_matches_euromillions_shape(self) -> None:
        result = ProviderResult(
            provider_key="test",
            provider_title="Test",
            source_url="https://example.com",
            detail="fixture",
            seed_bytes=b"fixture-seed",
            raw_preview="fixture",
        )
        grids = generate_grids(GAMES[0], result, 3)
        self.assertEqual(len(grids), 3)
        for grid in grids:
            self.assertEqual(len(grid.fields[0].values), 5)
            self.assertEqual(len(grid.fields[1].values), 2)
            self.assertTrue(all(1 <= value <= 50 for value in grid.fields[0].values))
            self.assertTrue(all(1 <= value <= 12 for value in grid.fields[1].values))


if __name__ == "__main__":
    unittest.main()
