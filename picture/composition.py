from collections.abc import Iterable

from canvas.layout import Cell, Layout, Pixels
from edits.effects import EditEffect


def _paint(rows, cells, color):
    for row, column in cells:
        rows[row][column] = color


def apply_coverage(base: Pixels, cells: Iterable[Cell], color: str) -> Pixels:
    rows = [list(row) for row in base]
    _paint(rows, cells, color)
    return tuple(tuple(row) for row in rows)


def compose_picture(layout: Layout, background: str, effects: Iterable[EditEffect] = ()) -> Pixels:
    rows = [[background] * layout.cols for _ in range(layout.rows)]
    for effect in sorted(effects, key=lambda effect: effect.sequence):
        _paint(rows, effect.cells, effect.color)
    return tuple(tuple(row) for row in rows)
