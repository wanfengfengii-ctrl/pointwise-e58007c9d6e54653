from dataclasses import dataclass
import json

from canvas.layout import Pixels


def require_revision_id(value):
    if type(value) is not int or not 0 < value <= 2**63 - 1:
        raise ValueError('revision_id must be a positive SQLite integer')
    return value


@dataclass(frozen=True)
class Revision:
    canvas_id: str
    revision_id: int
    pixels: Pixels

    def to_payload(self):
        return {'canvas_id': self.canvas_id, 'revision_id': self.revision_id,
                'pixels': self.pixels}


def init_revision_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS revisions (
            revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
            canvas_id TEXT NOT NULL REFERENCES canvases (canvas_id),
            pixels_json TEXT NOT NULL,
            UNIQUE (canvas_id, revision_id)
        )
    ''')
    connection.execute('''
        CREATE TABLE IF NOT EXISTS picture_heads (
            canvas_id TEXT PRIMARY KEY NOT NULL,
            revision_id INTEGER NOT NULL,
            FOREIGN KEY (canvas_id, revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def append_revision(connection, canvas_id, pixels):
    cursor = connection.execute('INSERT INTO revisions (canvas_id, pixels_json) VALUES (?, ?)',
                                (canvas_id, json.dumps(pixels)))
    revision_id = cursor.lastrowid
    connection.execute('''
        INSERT INTO picture_heads (canvas_id, revision_id) VALUES (?, ?)
        ON CONFLICT (canvas_id) DO UPDATE SET revision_id = excluded.revision_id
    ''', (canvas_id, revision_id))
    return Revision(canvas_id, revision_id, pixels)


def _read_revision(row):
    if row is None:
        return None
    pixels = tuple(tuple(line) for line in json.loads(row['pixels_json']))
    return Revision(row['canvas_id'], row['revision_id'], pixels)


def find_current_revision(connection, canvas_id):
    row = connection.execute('''
        SELECT revisions.* FROM picture_heads
        JOIN revisions USING (canvas_id, revision_id)
        WHERE picture_heads.canvas_id = ?
    ''', (canvas_id,)).fetchone()
    return _read_revision(row)


def find_revision(connection, canvas_id, revision_id):
    row = connection.execute('''
        SELECT * FROM revisions WHERE canvas_id = ? AND revision_id = ?
    ''', (canvas_id, revision_id)).fetchone()
    return _read_revision(row)
