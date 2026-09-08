from __future__ import annotations

import curses
import locale
import textwrap
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .games import GAMES, Game
from .logic import GeneratedGrid, generate_grids
from .providers import PROVIDERS, ProviderError, ProviderResult

locale.setlocale(locale.LC_ALL, "")


CP_DEFAULT = 1
CP_TITLE = 2
CP_LABEL = 3
CP_VALUE = 4
CP_PROVIDER = 5
CP_NUMBER = 6
CP_ERROR = 7
CP_BORDER = 8
CP_HINT = 9
CP_SUBTLE = 10

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
SPINNER_MS = 80


@dataclass
class ProviderOutput:
    title: str
    result: ProviderResult | None = None
    grids: list[GeneratedGrid] = field(default_factory=list)
    error: str | None = None

    @property
    def pending(self) -> bool:
        return self.result is None and self.error is None


@dataclass
class AppState:
    game_index: int = 0
    grids_per_provider: int = 1
    status: str = "Press g to generate one grid from each provider."
    outputs: list[ProviderOutput] = field(default_factory=list)
    error: str | None = None
    spinner: str = ""

    @property
    def game(self) -> Game:
        return GAMES[self.game_index]


def _init_colors() -> None:
    curses.start_color()
    # Prefer the terminal's actual default background. On dark themes this is
    # usually true black; forcing COLOR_BLACK tends to pick up palette slot 0,
    # which many themes (e.g. Solarized Dark) render as a washed-out grey.
    try:
        curses.use_default_colors()
        bg = -1
    except curses.error:
        bg = curses.COLOR_BLACK
    curses.init_pair(CP_DEFAULT, curses.COLOR_WHITE, bg)
    curses.init_pair(CP_TITLE, curses.COLOR_CYAN, bg)
    curses.init_pair(CP_LABEL, curses.COLOR_MAGENTA, bg)
    curses.init_pair(CP_VALUE, curses.COLOR_WHITE, bg)
    curses.init_pair(CP_PROVIDER, curses.COLOR_GREEN, bg)
    curses.init_pair(CP_NUMBER, curses.COLOR_YELLOW, bg)
    curses.init_pair(CP_ERROR, curses.COLOR_RED, bg)
    curses.init_pair(CP_BORDER, curses.COLOR_BLUE, bg)
    curses.init_pair(CP_HINT, curses.COLOR_CYAN, bg)
    curses.init_pair(CP_SUBTLE, curses.COLOR_WHITE, bg)


def _safe_addstr(stdscr: curses.window, y: int, x: int, text: str, attr: int = 0) -> None:
    try:
        stdscr.addstr(y, x, text, attr)
    except curses.error:
        pass


def _wrap(text: str, width: int) -> list[str]:
    if not text:
        return [""]
    return textwrap.wrap(text, width=max(10, width)) or [""]


def _draw_border(stdscr: curses.window, height: int, width: int, attr: int) -> None:
    hbar = "─" * max(0, width - 2)
    _safe_addstr(stdscr, 0, 0, "┌" + hbar + "┐", attr)
    for row in range(1, height - 1):
        _safe_addstr(stdscr, row, 0, "│", attr)
        _safe_addstr(stdscr, row, width - 1, "│", attr)
    _safe_addstr(stdscr, height - 1, 0, "└" + hbar, attr)
    try:
        stdscr.insstr(height - 1, width - 1, "┘", attr)
    except curses.error:
        pass


def _draw_divider(stdscr: curses.window, row: int, width: int, attr: int) -> None:
    hbar = "─" * max(0, width - 2)
    _safe_addstr(stdscr, row, 0, "├" + hbar + "┤", attr)


def _draw_grid_line(
    stdscr: curses.window, row: int, start_col: int, max_col: int, grid: GeneratedGrid
) -> None:
    x = start_col
    seq = f"#{grid.sequence:02d}"
    if x + len(seq) > max_col:
        return
    _safe_addstr(stdscr, row, x, seq, curses.color_pair(CP_SUBTLE) | curses.A_DIM)
    x += len(seq) + 2

    for i, fld in enumerate(grid.fields):
        if i > 0:
            if x + 3 > max_col:
                return
            _safe_addstr(stdscr, row, x, "·", curses.color_pair(CP_SUBTLE) | curses.A_DIM)
            x += 3
        label = f"{fld.label} "
        if x + len(label) > max_col:
            return
        _safe_addstr(stdscr, row, x, label, curses.color_pair(CP_LABEL))
        x += len(label)
        for j, value in enumerate(fld.values):
            chip = f"{value:02d}"
            if j > 0:
                if x + 1 > max_col:
                    return
                x += 1
            if x + len(chip) > max_col:
                return
            _safe_addstr(stdscr, row, x, chip, curses.color_pair(CP_NUMBER) | curses.A_BOLD)
            x += len(chip)


def _render(stdscr: curses.window, state: AppState, height: int, width: int) -> None:
    border_attr = curses.color_pair(CP_BORDER)
    _draw_border(stdscr, height, width, border_attr)

    title = "🔮 QLoto 🎲"
    subtitle = "⚛ quantum-backed lottery grids — you win in some branch, probably"
    _safe_addstr(stdscr, 1, 3, title, curses.color_pair(CP_TITLE) | curses.A_BOLD)
    sub_max = max(0, width - 6)
    _safe_addstr(
        stdscr, 2, 3, subtitle[:sub_max], curses.color_pair(CP_SUBTLE) | curses.A_DIM
    )

    _draw_divider(stdscr, 3, width, border_attr)

    row = 4
    label_col = 3
    value_col = 22
    value_width = max(10, width - value_col - 3)

    _safe_addstr(stdscr, row, label_col, "GAME", curses.color_pair(CP_LABEL))
    _safe_addstr(
        stdscr, row, value_col, state.game.title, curses.color_pair(CP_VALUE) | curses.A_BOLD
    )
    row += 1

    desc_lines = _wrap(state.game.description, value_width)
    _safe_addstr(stdscr, row, label_col, "DRAW", curses.color_pair(CP_LABEL))
    _safe_addstr(stdscr, row, value_col, desc_lines[0], curses.color_pair(CP_SUBTLE))
    row += 1
    for extra in desc_lines[1:]:
        _safe_addstr(stdscr, row, value_col, extra, curses.color_pair(CP_SUBTLE))
        row += 1

    _safe_addstr(stdscr, row, label_col, "GRIDS", curses.color_pair(CP_LABEL))
    grids_text = (
        "1 per provider"
        if state.grids_per_provider == 1
        else f"{state.grids_per_provider} per provider"
    )
    _safe_addstr(
        stdscr, row, value_col, grids_text, curses.color_pair(CP_VALUE) | curses.A_BOLD
    )
    row += 1

    _draw_divider(stdscr, row, width, border_attr)
    row += 1

    footer_rows = 4  # divider + status + hint + bottom border
    content_limit = height - footer_rows
    content_right = width - 3

    if not state.outputs:
        if row < content_limit:
            msg = "No grids yet — press g to pull fresh randomness from every provider."
            _safe_addstr(
                stdscr, row + 1, 3, msg, curses.color_pair(CP_SUBTLE) | curses.A_DIM
            )
    else:
        for idx, output in enumerate(state.outputs):
            if row >= content_limit:
                break
            _safe_addstr(stdscr, row, 3, "◆", curses.color_pair(CP_PROVIDER) | curses.A_BOLD)
            _safe_addstr(
                stdscr, row, 5, output.title, curses.color_pair(CP_PROVIDER) | curses.A_BOLD
            )
            if output.result:
                meta = f"— {output.result.detail}"
            elif output.pending:
                meta = f"— {state.spinner} fetching…"
            else:
                meta = ""
            if meta:
                meta_col = 5 + len(output.title) + 2
                meta_max = max(0, width - meta_col - 3)
                if meta_max > 0:
                    _safe_addstr(
                        stdscr,
                        row,
                        meta_col,
                        meta[:meta_max],
                        curses.color_pair(CP_SUBTLE) | curses.A_DIM,
                    )
            row += 1

            if output.error:
                if row >= content_limit:
                    break
                msg = f"  ⚠ {output.error}"
                _safe_addstr(
                    stdscr, row, 3, msg[: max(0, width - 6)], curses.color_pair(CP_ERROR)
                )
                row += 1

            for grid in output.grids:
                if row >= content_limit:
                    break
                _draw_grid_line(stdscr, row, 5, content_right, grid)
                row += 1

            if idx < len(state.outputs) - 1 and row < content_limit:
                row += 1  # spacer between providers

    divider_row = height - 4
    status_row = height - 3
    hint_row = height - 2
    _draw_divider(stdscr, divider_row, width, border_attr)

    status_msg = state.error or state.status
    status_attr = (
        curses.color_pair(CP_ERROR) | curses.A_BOLD
        if state.error
        else curses.color_pair(CP_VALUE)
    )
    _safe_addstr(stdscr, status_row, 3, status_msg[: max(0, width - 6)], status_attr)

    controls = "↑/↓ game    ←/→ grids/provider    ↵/g generate    q quit"
    _safe_addstr(
        stdscr, hint_row, 3, controls[: max(0, width - 6)], curses.color_pair(CP_HINT) | curses.A_DIM
    )


def _frame(stdscr: curses.window, state: AppState) -> None:
    curses.update_lines_cols()
    stdscr.erase()
    height, width = stdscr.getmaxyx()
    if height < 22 or width < 76:
        _safe_addstr(
            stdscr,
            0,
            0,
            "Terminal too small. Please resize to at least 76x22.",
            curses.color_pair(CP_ERROR),
        )
    else:
        _render(stdscr, state, height, width)
    stdscr.refresh()


def _generate(stdscr: curses.window, state: AppState) -> None:
    state.error = None
    state.outputs = [ProviderOutput(title=p.title) for p in PROVIDERS]
    state.status = "Pulling fresh randomness from every provider in parallel…"
    pool = ThreadPoolExecutor(max_workers=len(PROVIDERS))
    futures = {pool.submit(p.fetch): out for p, out in zip(PROVIDERS, state.outputs)}
    frame = 0
    stdscr.timeout(SPINNER_MS)  # getch doubles as the frame sleep; keys are dropped
    try:
        while futures:
            for future in [f for f in futures if f.done()]:
                out = futures.pop(future)
                try:
                    out.result = future.result()
                    out.grids = generate_grids(state.game, out.result, state.grids_per_provider)
                except ProviderError as exc:
                    out.error = str(exc)
                except Exception as exc:  # pragma: no cover - defensive UI guardrail
                    out.error = f"Unexpected: {exc}"
            state.spinner = SPINNER[frame % len(SPINNER)]
            frame += 1
            _frame(stdscr, state)
            stdscr.getch()
    finally:
        stdscr.timeout(-1)
        pool.shutdown(wait=False)
    failed = sum(1 for o in state.outputs if o.error)
    if failed == 0:
        per = "" if state.grids_per_provider == 1 else f" ({state.grids_per_provider} per provider)"
        state.status = f"Generated {state.game.title} grids from every provider{per}."
    elif failed < len(state.outputs):
        state.status = "Generated grids — some providers failed (see above)."
    else:
        state.status = "All providers failed — check your connection."


def _handle_key(stdscr: curses.window, state: AppState, key: int) -> bool:
    if key in (ord("q"), ord("Q")):
        return False
    if key == curses.KEY_UP:
        state.game_index = (state.game_index - 1) % len(GAMES)
    elif key == curses.KEY_DOWN:
        state.game_index = (state.game_index + 1) % len(GAMES)
    elif key in (curses.KEY_RIGHT, ord("+"), ord("=")):
        state.grids_per_provider = min(12, state.grids_per_provider + 1)
    elif key in (curses.KEY_LEFT, ord("-"), ord("_")):
        state.grids_per_provider = max(1, state.grids_per_provider - 1)
    elif key in (ord("g"), ord("G"), ord("r"), ord("R"), curses.KEY_ENTER, 10, 13):
        _generate(stdscr, state)
    return True


def _main(stdscr: curses.window) -> None:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    _init_colors()
    stdscr.bkgd(" ", curses.color_pair(CP_DEFAULT))
    stdscr.nodelay(False)
    stdscr.keypad(True)

    state = AppState()

    while True:
        _frame(stdscr, state)
        key = stdscr.getch()
        if key == curses.KEY_RESIZE:
            continue
        if not _handle_key(stdscr, state, key):
            break


def main() -> None:
    curses.wrapper(_main)
