from dataclasses import dataclass


@dataclass(frozen=True)
class UndoReceipt:
    canvas_id: str
    operation_id: str
    target_id: str
    revision_id: int

    def to_payload(self):
        return {'canvas_id': self.canvas_id, 'operation_id': self.operation_id,
                'target_id': self.target_id, 'revision_id': self.revision_id}


def init_undo_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS undo_receipts (
            canvas_id TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            revision_id INTEGER NOT NULL UNIQUE,
            PRIMARY KEY (canvas_id, operation_id),
            FOREIGN KEY (canvas_id, target_id)
                REFERENCES edit_receipts (canvas_id, operation_id),
            FOREIGN KEY (canvas_id, revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def find_undo_receipt(connection, canvas_id, operation_id):
    row = connection.execute('''
        SELECT canvas_id, operation_id, target_id, revision_id
        FROM undo_receipts WHERE canvas_id = ? AND operation_id = ?
    ''', (canvas_id, operation_id)).fetchone()
    return None if row is None else UndoReceipt(*row)


def save_undo_receipt(connection, receipt):
    connection.execute('''
        INSERT INTO undo_receipts (canvas_id, operation_id, target_id, revision_id)
        VALUES (?, ?, ?, ?)
    ''', (receipt.canvas_id, receipt.operation_id, receipt.target_id, receipt.revision_id))


def list_withdrawn_edit_ids(connection, canvas_id):
    rows = connection.execute('''
        SELECT DISTINCT target_id FROM undo_receipts WHERE canvas_id = ?
    ''', (canvas_id,))
    return {row['target_id'] for row in rows}
