from canvas.catalog import RequestConflict, require_canvas, require_id
from canvas.database import write_transaction
from borrow.rendering import active_local_effects, render_underlay
from borrow.windows import (
    LAYER_POLICY,
    ColorWindow,
    find_source_window,
    find_target_window,
    find_window,
    save_window,
)
from picture.revisions import append_revision, find_current_revision


def _coordinate(value, field):
    if type(value) is not int or value < 0:
        raise ValueError(f'{field} must be a nonnegative integer')
    return value


def open_color_window(connection, window_id, source_canvas_id, target_canvas_id,
                      row, start_col, end_col):
    window_id = require_id(window_id, 'window_id')
    source_canvas_id = require_id(source_canvas_id, 'source_canvas_id')
    target_canvas_id = require_id(target_canvas_id, 'target_canvas_id')
    if source_canvas_id == target_canvas_id:
        raise ValueError('source and target must be different canvases')
    row = _coordinate(row, 'row')
    start_col = _coordinate(start_col, 'start_col')
    if type(end_col) is not int or end_col <= start_col:
        raise ValueError('the strip must be a nonempty [start_col, end_col) range')

    requested = (source_canvas_id, target_canvas_id, row, start_col, end_col)

    with write_transaction(connection):
        existing = find_window(connection, window_id)
        if existing is not None:
            current = (existing.source_canvas_id, existing.target_canvas_id,
                       existing.row, existing.start_col, existing.end_col)
            if current != requested:
                raise RequestConflict('window_id was already accepted with other parameters')
            return existing

        source_canvas = require_canvas(connection, source_canvas_id)
        target_canvas = require_canvas(connection, target_canvas_id)

        # Each wall takes part in at most one fixed one-way window.
        if find_target_window(connection, target_canvas_id) is not None or \
                find_source_window(connection, target_canvas_id) is not None:
            raise RequestConflict(f'canvas {target_canvas_id!r} already belongs to a window')
        if find_target_window(connection, source_canvas_id) is not None or \
                find_source_window(connection, source_canvas_id) is not None:
            raise RequestConflict(f'canvas {source_canvas_id!r} already belongs to a window')

        if row >= target_canvas.layout.rows or row >= source_canvas.layout.rows:
            raise ValueError('strip row is outside one of the canvases')
        if end_col > target_canvas.layout.cols or end_col > source_canvas.layout.cols:
            raise ValueError('strip columns must stay inside both canvases')
        strip_cells = tuple((row, column) for column in range(start_col, end_col))
        if any(target_canvas.layout.is_protected(cell) for cell in strip_cells) or \
                any(source_canvas.layout.is_protected(cell) for cell in strip_cells):
            raise ValueError('the strip must contain no protected cells')
        if set(source_canvas.palette.colors) != set(target_canvas.palette.colors):
            raise ValueError('the two canvases must use the same palette')

        source_revision = find_current_revision(connection, source_canvas_id)
        if source_revision is None:
            raise ValueError(f'unknown canvas {source_canvas_id!r}')

        strip_cells = tuple((row, column) for column in range(start_col, end_col))
        effects = active_local_effects(connection, target_canvas_id)
        pixels = render_underlay(target_canvas, source_revision.pixels, strip_cells, effects)
        new_target = append_revision(connection, target_canvas_id, pixels)
        window = ColorWindow(
            window_id, source_canvas_id, target_canvas_id, row, start_col, end_col,
            LAYER_POLICY, source_revision.revision_id, new_target.revision_id,
        )
        save_window(connection, window)
        return window
