from canvas.catalog import RequestConflict, require_canvas, require_id
from canvas.database import write_transaction
from borrow.rendering import (
    active_local_effects,
    compose_underlay,
    refresh_target_window,
)
from borrow.windows import find_source_window, find_target_window
from edits.receipts import find_edit_receipt
from picture.composition import compose_picture
from picture.revisions import append_revision, find_current_revision
from picture.undo_log import UndoReceipt, find_undo_receipt, list_withdrawn_edit_ids, save_undo_receipt


def undo_edit(connection, canvas_id, operation_id, target_id):
    canvas_id = require_id(canvas_id, 'canvas_id')
    operation_id = require_id(operation_id, 'operation_id')
    target_id = require_id(target_id, 'target_id')

    with write_transaction(connection):
        previous = find_undo_receipt(connection, canvas_id, operation_id)
        if previous is not None:
            if previous.target_id != target_id:
                raise RequestConflict('undo operation_id was already accepted for another target')
            return previous

        canvas = require_canvas(connection, canvas_id)
        if find_edit_receipt(connection, canvas_id, target_id) is None:
            raise ValueError('undo target must be an accepted edit on this canvas')

        target_window = find_target_window(connection, canvas_id)
        source_window = find_source_window(connection, canvas_id)

        # Removing one local pen keeps the original coverage of every other
        # pen; only the withdrawn effect drops out of the active set.
        withdrawn = list_withdrawn_edit_ids(connection, canvas_id)
        withdrawn.add(target_id)
        effects = active_local_effects(connection, canvas_id, withdrawn)
        if target_window is not None:
            source = find_current_revision(connection, target_window.source_canvas_id)
            if source is None:
                raise RuntimeError('source wall has no current revision')
            pixels = compose_underlay(canvas, source.pixels, target_window, effects)
        else:
            pixels = compose_picture(canvas.layout, canvas.palette.background, effects)
        revision = append_revision(connection, canvas_id, pixels)
        receipt = UndoReceipt(canvas_id, operation_id, target_id, revision.revision_id)
        save_undo_receipt(connection, receipt)

        # Withdrawing a source pen may reveal different borrowed colors on the
        # target; both walls' formal revisions land in this same submission.
        if source_window is not None:
            refresh_target_window(connection, source_window)
        return receipt
