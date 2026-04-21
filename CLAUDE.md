# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

- Run the TUI: `uv run python -m qloto`
- Run all tests: `uv run python -m unittest discover -s tests -v`
- Run a single test: `uv run python -m unittest tests.test_logic.ByteStreamTests.test_randbelow_stays_in_range`

`pyproject.toml` declares no external dependencies and `[tool.uv] package = false` — the project runs directly from source against the stdlib. Python 3.11+ is required.

## Architecture

Four modules under `qloto/`, each with a single narrow responsibility:

- `providers.py` — fetches bytes from external randomness services. Each `RandomnessProvider` subclass returns a `ProviderResult` carrying `seed_bytes` plus display metadata. `AnuProvider` consumes raw uint16 values from the ANU QRNG API directly; `CurbyProvider` and `NistBeaconProvider` hash the canonical JSON payload (`json.dumps(sort_keys=True)` → `sha256`) locally to derive deterministic seeds without assuming a specific field layout per beacon.
- `logic.py` — `ByteStream` wraps the provider's seed and extends it on demand by hashing `seed || counter`, so a 32-byte beacon seed can still serve many grids. `randbelow` uses rejection sampling over 32-bit candidates. `draw_field` handles both unique (pop-from-population) and non-unique draws; `generate_grids` is the entry point that ties a `Game` to a `ProviderResult`.
- `games.py` — pure data: frozen `Game`/`NumberField` dataclasses. `NumberField.unique` controls draw-with-replacement; `sort_values` controls display ordering (e.g. Powerball's bonus ball stays unsorted).
- `app.py` — curses TUI. A single `_render` draws a Unicode-box-bordered black-background layout: title bar, a labelled game/grids-per-provider block, a per-provider section (one `ProviderOutput` each, showing that provider's grids or its fetch error), and a two-line footer (status + controls hint). Colors are initialised in `_init_colors` as named pairs (`CP_TITLE`, `CP_LABEL`, `CP_NUMBER`, …) and `stdscr.bkgd` paints the whole window black. Every `addstr` goes through `_safe_addstr`; the bottom-right corner uses `insstr` to avoid the scroll-past-end curses error. `curses.update_lines_cols()` runs every frame and `KEY_RESIZE` triggers a repaint. `locale.setlocale(LC_ALL, "")` is called at import time so the box-drawing glyphs render as UTF-8.

Data flow for a generation: key press → `_generate` iterates **every** provider in `PROVIDERS`, runs `generate_grids(game, result, grids_per_provider)` on each success, and stores per-provider results as a `list[ProviderOutput]` on `AppState`. Per-provider `ProviderError` is attached to that provider's `ProviderOutput.error` rather than aborting the whole generation — the TUI shows partial results when some providers fail.

## Notes for changes

- Adding a new game means appending a `Game` to the `GAMES` tuple in `games.py`; no other module needs editing.
- Adding a new provider: subclass `RandomnessProvider`, implement `fetch()` returning a `ProviderResult`, and append to `PROVIDERS` in `providers.py`. Prefer hashing the canonical JSON via `_canonical_seed` for beacon-style endpoints.
- Keep curses drawers using the `height` parameter (not `curses.LINES`) so resize is handled correctly, and route writes through `_safe_addstr` to tolerate edge-of-window `curses.error`.
