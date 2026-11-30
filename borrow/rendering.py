from canvas.catalog import Canvas
from canvas.layout import Cell, Pixels
from borrow.windows import LAYER_POLICY, ColorWindow
from edits.effects import load_active_effects
from picture.composition import compose_picture
from picture.revisions import append_revision, find_current_revision
from picture.undo_log import list_withdrawn_edit_ids


def render_underlay(canvas: Canvas, source_pixels: Pixels,
                    strip_cells: tuple[Cell, ...], effects) -> Pixels:
    """Render a target wall with the borrowed strip beneath all local pens.

    ``underlay`` is the service's single selected stacking policy: the strip
    samples ``source_pixels`` (the source wall's current formal picture), then
    the target's active local strokes are painted over it in admission order.
    """
    rows = [[canvas.palette.background] * canvas.layout.cols
            for _ in range(canvas.layout.rows)]
    for row, column in strip_cells:
        rows[row][column] = source_pixels[row][column]
    for effect in sorted(effects, key=lambda effect: effect.sequence):
        for row, column in effect.cells:
            rows[row][column] = effect.color
    return tuple(tuple(line) for line in rows)


def compose_underlay(canvas: Canvas, source_pixels: Pixels,
                     window: ColorWindow, effects) -> Pixels:
    if window.layer_policy != LAYER_POLICY:
        raise RuntimeError(f'unsupported layer policy {window.layer_policy!r}')
    return render_underlay(canvas, source_pixels, window.cells, effects)


def active_local_effects(connection, canvas_id, withdrawn_ids=None):
    if withdrawn_ids is None:
        withdrawn_ids = list_withdrawn_edit_ids(connection, canvas_id)
    return load_active_effects(connection, canvas_id, withdrawn_ids)


def visible_pixels(connection, canvas: Canvas, window: ColorWindow | None = None,
                   source_pixels: Pixels | None = None) -> Pixels:
    """Current visible pixels of a wall, including any borrowed strip."""
    effects = active_local_effects(connection, canvas.canvas_id)
    if window is None:
        return compose_picture(canvas.layout, canvas.palette.background, effects)
    if source_pixels is None:
        source = find_current_revision(connection, window.source_canvas_id)
        if source is None:
            raise RuntimeError('source wall has no current revision')
        source_pixels = source.pixels
    return compose_underlay(canvas, source_pixels, window, effects)


def refresh_target_window(connection, window: ColorWindow) -> int | None:
    """Re-render a target wall after a source change.

    A target revision is appended only when the visible picture actually
    changes. The caller already holds a write transaction, so a visible source
    change commits the source and target revisions in the same submission.
    """
    from canvas.catalog import require_canvas
    source = find_current_revision(connection, window.source_canvas_id)
    if source is None:
        raise RuntimeError('source wall has no current revision')
    target_canvas = require_canvas(connection, window.target_canvas_id)
    rendered = visible_pixels(connection, target_canvas, window, source.pixels)
    current = find_current_revision(connection, window.target_canvas_id)
    if current is not None and current.pixels == rendered:
        return None
    revision = append_revision(connection, window.target_canvas_id, rendered)
    return revision.revision_id
