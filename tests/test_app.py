import time
import unittest
from unittest import mock

from qloto import app
from qloto.providers import ProviderError, ProviderResult


class _FakeProvider:
    def __init__(self, title: str, delay: float, fail: bool = False) -> None:
        self.title = title
        self.delay = delay
        self.fail = fail

    def fetch(self) -> ProviderResult:
        time.sleep(self.delay)
        if self.fail:
            raise ProviderError("boom")
        return ProviderResult(
            provider_key=self.title.lower(),
            provider_title=self.title,
            source_url="fake://",
            detail="fake",
            seed_bytes=bytes(range(64)),
            raw_preview="",
        )


class _FakeScreen:
    def __init__(self) -> None:
        self.frames = 0

    def timeout(self, ms: int) -> None:
        self.ms = ms

    def getch(self) -> int:
        time.sleep(self.ms / 1000 if self.ms > 0 else 0)
        return -1


class GenerateTests(unittest.TestCase):
    def test_spinner_loop_fills_each_provider_as_it_lands(self) -> None:
        providers = (
            _FakeProvider("Fast", 0.0),
            _FakeProvider("Slow", 0.3),
            _FakeProvider("Broken", 0.1, fail=True),
        )
        screen = _FakeScreen()
        state = app.AppState()
        seen_spinner = set()

        def frame(_stdscr, st):
            screen.frames += 1
            seen_spinner.add(st.spinner)

        with mock.patch.object(app, "PROVIDERS", providers), mock.patch.object(app, "_frame", frame):
            app._generate(screen, state)

        self.assertGreater(screen.frames, 2)
        self.assertGreater(len(seen_spinner), 1)
        self.assertEqual(screen.ms, -1)  # blocking getch restored
        fast, slow, broken = state.outputs
        self.assertEqual(len(fast.grids), 1)
        self.assertEqual(len(slow.grids), 1)
        self.assertEqual(broken.error, "boom")
        self.assertFalse(any(o.pending for o in state.outputs))
        self.assertIn("some providers failed", state.status)


if __name__ == "__main__":
    unittest.main()
