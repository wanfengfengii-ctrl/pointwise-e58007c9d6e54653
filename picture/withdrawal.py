from canvas.catalog import RequestConflict, require_canvas, require_id
from canvas.database import write_transaction
from edits.effects import load_active_effects
from edits.receipts import find_edit_receipt
from picture.composition import compose_picture
from picture.revisions import append_revision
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

        withdrawn = list_withdrawn_edit_ids(connection, canvas_id)
        withdrawn.add(target_id)
        effects = load_active_effects(connection, canvas_id, withdrawn)
        pixels = compose_picture(canvas.layout, canvas.palette.background, effects)
        revision = append_revision(connection, canvas_id, pixels)
        receipt = UndoReceipt(canvas_id, operation_id, target_id, revision.revision_id)
        save_undo_receipt(connection, receipt)
        return receipt
