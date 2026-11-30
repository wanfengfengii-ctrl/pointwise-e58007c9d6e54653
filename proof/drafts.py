from dataclasses import dataclass
import json

from canvas.layout import Cell, Pixels


@dataclass(frozen=True)
class Draft:
    canvas_id: str
    draft_id: str
    base_revision_id: int
    edit: dict
    pixels: Pixels
    changes: tuple[Cell, ...]


def init_draft_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS drafts (
            canvas_id TEXT NOT NULL,
            draft_id TEXT NOT NULL,
            base_revision_id INTEGER NOT NULL,
            edit_json TEXT NOT NULL,
            pixels_json TEXT NOT NULL,
            changes_json TEXT NOT NULL,
            PRIMARY KEY (canvas_id, draft_id),
            FOREIGN KEY (canvas_id, base_revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def save_draft(connection, draft):
    connection.execute('''
        INSERT INTO drafts (canvas_id, draft_id, base_revision_id, edit_json,
                            pixels_json, changes_json)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (canvas_id, draft_id) DO UPDATE SET
            base_revision_id = excluded.base_revision_id,
            edit_json = excluded.edit_json,
            pixels_json = excluded.pixels_json,
            changes_json = excluded.changes_json
    ''', (draft.canvas_id, draft.draft_id, draft.base_revision_id,
          json.dumps(draft.edit), json.dumps(draft.pixels), json.dumps(draft.changes)))
