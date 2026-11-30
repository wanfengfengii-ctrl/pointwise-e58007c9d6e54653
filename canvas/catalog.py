from dataclasses import dataclass
import json

from canvas.layout import Layout
from canvas.palette import Palette


class RequestConflict(ValueError):
    pass


def require_id(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} must be a nonblank string')
    value.encode('utf-8')
    return value


@dataclass(frozen=True)
class Canvas:
    canvas_id: str
    layout: Layout
    palette: Palette


def init_canvas_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS canvases (
            canvas_id TEXT PRIMARY KEY NOT NULL,
            rows INTEGER NOT NULL CHECK (rows > 0),
            cols INTEGER NOT NULL CHECK (cols > 0),
            background TEXT NOT NULL,
            palette_json TEXT NOT NULL,
            protected_json TEXT NOT NULL
        )
    ''')


def insert_canvas(connection, canvas):
    connection.execute('''
        INSERT INTO canvases (canvas_id, rows, cols, background, palette_json, protected_json)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (canvas.canvas_id, canvas.layout.rows, canvas.layout.cols,
          canvas.palette.background, json.dumps(canvas.palette.colors),
          json.dumps(sorted(canvas.layout.protected))))


def find_canvas(connection, canvas_id):
    row = connection.execute('SELECT * FROM canvases WHERE canvas_id = ?',
                             (canvas_id,)).fetchone()
    if row is None:
        return None
    protected = frozenset(tuple(cell) for cell in json.loads(row['protected_json']))
    layout = Layout(row['rows'], row['cols'], protected)
    palette = Palette(row['background'], tuple(json.loads(row['palette_json'])))
    return Canvas(row['canvas_id'], layout, palette)


def require_canvas(connection, canvas_id):
    canvas = find_canvas(connection, require_id(canvas_id, 'canvas_id'))
    if canvas is None:
        raise ValueError(f'unknown canvas {canvas_id!r}')
    return canvas
