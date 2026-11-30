from dataclasses import dataclass

Cell = tuple[int, int]
Pixels = tuple[tuple[str, ...], ...]


def parse_cell(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('a cell must be a pair of integer indices')
    row, column = value
    if type(row) is not int or type(column) is not int:
        raise ValueError('cell indices must be integers')
    return row, column


@dataclass(frozen=True)
class Layout:
    rows: int
    cols: int
    protected: frozenset[Cell]

    def contains(self, cell):
        row, column = cell
        return 0 <= row < self.rows and 0 <= column < self.cols

    def require_cell(self, value, *, paintable=False):
        cell = parse_cell(value)
        if not self.contains(cell):
            raise ValueError(f'cell {cell} is outside the canvas')
        if paintable and self.is_protected(cell):
            raise ValueError(f'cell {cell} is protected')
        return cell

    def is_protected(self, cell):
        return cell in self.protected

    def iter_cells(self):
        for row in range(self.rows):
            for column in range(self.cols):
                yield row, column

    def iter_neighbors(self, cell):
        row, column = cell
        adjacent = ((row - 1, column), (row + 1, column),
                    (row, column - 1), (row, column + 1))
        for neighbor in adjacent:
            if self.contains(neighbor):
                yield neighbor


def build_layout(rows, cols, protected):
    if type(rows) is not int or type(cols) is not int or rows < 1 or cols < 1:
        raise ValueError('rows and cols must be positive integers')
    if not isinstance(protected, (list, tuple)):
        raise ValueError('protected must be an array of cells')
    rectangle = Layout(rows, cols, frozenset())
    cells = frozenset(rectangle.require_cell(cell) for cell in protected)
    return Layout(rows, cols, cells)
