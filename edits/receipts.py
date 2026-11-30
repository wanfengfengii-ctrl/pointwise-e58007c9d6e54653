from dataclasses import dataclass
import json


@dataclass(frozen=True)
class EditReceipt:
    canvas_id: str
    operation_id: str
    sequence: int
    request: dict
    revision_id: int

    def to_payload(self):
        return {
            'canvas_id': self.canvas_id,
            'operation_id': self.operation_id,
            'revision_id': self.revision_id,
            'sequence': self.sequence,
        }


def init_edit_receipt_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS edit_receipts (
            canvas_id TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            sequence INTEGER NOT NULL CHECK (sequence > 0),
            request_json TEXT NOT NULL,
            revision_id INTEGER NOT NULL UNIQUE,
            PRIMARY KEY (canvas_id, operation_id),
            UNIQUE (canvas_id, sequence),
            FOREIGN KEY (canvas_id, revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def _receipt(row):
    return EditReceipt(row['canvas_id'], row['operation_id'], row['sequence'],
                       json.loads(row['request_json']), row['revision_id'])


def find_edit_receipt(connection, canvas_id, operation_id):
    row = connection.execute('''
        SELECT * FROM edit_receipts WHERE canvas_id = ? AND operation_id = ?
    ''', (canvas_id, operation_id)).fetchone()
    return None if row is None else _receipt(row)


def list_edit_receipts(connection, canvas_id):
    rows = connection.execute('''
        SELECT * FROM edit_receipts WHERE canvas_id = ? ORDER BY sequence
    ''', (canvas_id,))
    return tuple(_receipt(row) for row in rows)


def next_edit_sequence(connection, canvas_id):
    row = connection.execute('''
        SELECT COALESCE(MAX(sequence), 0) + 1 FROM edit_receipts WHERE canvas_id = ?
    ''', (canvas_id,)).fetchone()
    return row[0]


def save_edit_receipt(connection, receipt):
    connection.execute('''
        INSERT INTO edit_receipts (canvas_id, operation_id, sequence, request_json, revision_id)
        VALUES (?, ?, ?, ?, ?)
    ''', (receipt.canvas_id, receipt.operation_id, receipt.sequence,
          json.dumps(receipt.request, sort_keys=True), receipt.revision_id))
