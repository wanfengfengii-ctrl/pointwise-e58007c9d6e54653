from dataclasses import dataclass
import json

from canvas.layout import Cell
from edits.receipts import list_edit_receipts


@dataclass(frozen=True)
class EditEffect:
    canvas_id: str
    operation_id: str
    sequence: int
    color: str
    cells: tuple[Cell, ...]


def init_edit_effect_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS edit_effects (
            canvas_id TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            color TEXT NOT NULL,
            cells_json TEXT NOT NULL,
            PRIMARY KEY (canvas_id, operation_id),
            FOREIGN KEY (canvas_id, operation_id)
                REFERENCES edit_receipts (canvas_id, operation_id)
        )
    ''')


def save_edit_effect(connection, effect):
    connection.execute('''
        INSERT INTO edit_effects (canvas_id, operation_id, color, cells_json)
        VALUES (?, ?, ?, ?)
    ''', (effect.canvas_id, effect.operation_id, effect.color, json.dumps(effect.cells)))


def load_active_effects(connection, canvas_id, withdrawn_ids):
    rows = connection.execute('''
        SELECT operation_id, color, cells_json FROM edit_effects WHERE canvas_id = ?
    ''', (canvas_id,))
    by_operation = {row['operation_id']: row for row in rows}
    effects = []
    for receipt in list_edit_receipts(connection, canvas_id):
        operation_id = receipt.operation_id
        if operation_id in withdrawn_ids:
            continue
        row = by_operation.get(operation_id)
        if row is None:
            raise RuntimeError(f'active edit {operation_id!r} has no saved coverage')
        cells = tuple(tuple(cell) for cell in json.loads(row['cells_json']))
        effects.append(EditEffect(canvas_id, operation_id, receipt.sequence, row['color'], cells))
    return tuple(effects)
