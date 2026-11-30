import base64
from dataclasses import dataclass


@dataclass(frozen=True)
class PublishedEdition:
    publication_id: int
    canvas_id: str
    revision_id: int
    artwork: bytes

    def to_payload(self):
        return {
            'publication_id': self.publication_id,
            'canvas_id': self.canvas_id,
            'revision_id': self.revision_id,
            'artwork_base64': base64.b64encode(self.artwork).decode('ascii'),
        }


def init_edition_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS editions (
            publication_id INTEGER PRIMARY KEY AUTOINCREMENT,
            canvas_id TEXT NOT NULL,
            revision_id INTEGER NOT NULL,
            artwork BLOB NOT NULL,
            FOREIGN KEY (canvas_id, revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def store_edition(connection, canvas_id, revision_id, artwork):
    cursor = connection.execute('''
        INSERT INTO editions (canvas_id, revision_id, artwork) VALUES (?, ?, ?)
    ''', (canvas_id, revision_id, artwork))
    return PublishedEdition(cursor.lastrowid, canvas_id, revision_id, artwork)


def find_edition(connection, publication_id):
    row = connection.execute('''
        SELECT publication_id, canvas_id, revision_id, artwork
        FROM editions WHERE publication_id = ?
    ''', (publication_id,)).fetchone()
    return None if row is None else PublishedEdition(*row)
