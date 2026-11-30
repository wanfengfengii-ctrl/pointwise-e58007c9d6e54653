from canvas.catalog import RequestConflict, require_canvas, require_id
from canvas.database import write_transaction
from canvas.layout import parse_cell
from canvas.palette import require_color_name
from edits.effects import EditEffect, save_edit_effect
from edits.fill import plan_fill
from edits.point import plan_point
from edits.receipts import EditReceipt, find_edit_receipt, next_edit_sequence, save_edit_receipt
from picture.composition import apply_coverage
from picture.revisions import append_revision
from picture.views import view_picture


def normalize_edit_request(edit):
    if not isinstance(edit, dict):
        raise ValueError('edit must be an object')
    kind = edit.get('kind')
    if kind == 'point':
        field = 'cell'
    elif kind == 'fill':
        field = 'seed'
    else:
        raise ValueError('edit kind must be point or fill')
    if edit.keys() != {'kind', field, 'color'}:
        raise ValueError(f'{kind} edit requires kind, {field}, and color')
    cell = list(parse_cell(edit[field]))
    return {'kind': kind, field: cell, 'color': require_color_name(edit['color'])}


def plan_edit(canvas, pixels, edit):
    if edit['kind'] == 'point':
        return plan_point(canvas.layout, canvas.palette, edit['cell'], edit['color'])
    return plan_fill(canvas.layout, canvas.palette, pixels, edit['seed'], edit['color'])


def apply_edit(connection, canvas_id, operation_id, edit):
    canvas_id = require_id(canvas_id, 'canvas_id')
    operation_id = require_id(operation_id, 'operation_id')
    request = normalize_edit_request(edit)

    with write_transaction(connection):
        previous = find_edit_receipt(connection, canvas_id, operation_id)
        if previous is not None:
            if previous.request != request:
                raise RequestConflict('edit operation_id was already accepted with other parameters')
            return previous

        canvas = require_canvas(connection, canvas_id)
        current = view_picture(connection, canvas_id)
        cells = plan_edit(canvas, current.pixels, request)
        color = request['color']
        sequence = next_edit_sequence(connection, canvas_id)
        revision = append_revision(connection, canvas_id, apply_coverage(current.pixels, cells, color))
        receipt = EditReceipt(canvas_id, operation_id, sequence, request, revision.revision_id)
        save_edit_receipt(connection, receipt)
        save_edit_effect(connection, EditEffect(canvas_id, operation_id, sequence, color, cells))
        return receipt
