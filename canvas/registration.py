from canvas.catalog import Canvas, RequestConflict, find_canvas, insert_canvas, require_id
from canvas.database import write_transaction
from canvas.layout import build_layout
from canvas.palette import validate_palette
from picture.composition import compose_picture
from picture.revisions import append_revision


def open_canvas(connection, canvas_id, rows, cols, background, palette, protected):
    canvas_id = require_id(canvas_id, 'canvas_id')
    layout = build_layout(rows, cols, protected)
    colors = validate_palette(background, palette)
    canvas = Canvas(canvas_id, layout, colors)

    with write_transaction(connection):
        if find_canvas(connection, canvas_id) is not None:
            raise RequestConflict(f'canvas {canvas_id!r} already exists')
        insert_canvas(connection, canvas)
        blank = compose_picture(layout, colors.background)
        return append_revision(connection, canvas_id, blank)
