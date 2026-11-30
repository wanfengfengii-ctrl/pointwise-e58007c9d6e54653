from dataclasses import dataclass


# The service selects exactly one stacking policy. ``underlay`` places the
# borrowed colors beneath every local stroke of the target wall, so removing a
# local pen reveals the current source colors.
LAYER_POLICY = 'underlay'


@dataclass(frozen=True)
class ColorWindow:
    window_id: str
    source_canvas_id: str
    target_canvas_id: str
    row: int
    start_col: int
    end_col: int
    layer_policy: str
    source_revision_id: int
    target_revision_id: int

    @property
    def cells(self):
        return tuple((self.row, column) for column in range(self.start_col, self.end_col))

    def to_receipt(self):
        return {
            'window_id': self.window_id,
            'layer_policy': self.layer_policy,
            'source_revision_id': self.source_revision_id,
            'target_revision_id': self.target_revision_id,
        }

    def to_payload(self):
        return self.to_receipt()


def init_window_schema(connection):
    connection.execute('''
        CREATE TABLE IF NOT EXISTS color_windows (
            window_id TEXT PRIMARY KEY NOT NULL,
            source_canvas_id TEXT NOT NULL UNIQUE,
            target_canvas_id TEXT NOT NULL UNIQUE,
            row_index INTEGER NOT NULL,
            start_col INTEGER NOT NULL,
            end_col INTEGER NOT NULL,
            layer_policy TEXT NOT NULL,
            source_revision_id INTEGER NOT NULL,
            target_revision_id INTEGER NOT NULL,
            CHECK (source_canvas_id <> target_canvas_id),
            CHECK (end_col > start_col),
            FOREIGN KEY (source_canvas_id) REFERENCES canvases (canvas_id),
            FOREIGN KEY (target_canvas_id) REFERENCES canvases (canvas_id),
            FOREIGN KEY (target_canvas_id, target_revision_id)
                REFERENCES revisions (canvas_id, revision_id),
            FOREIGN KEY (source_canvas_id, source_revision_id)
                REFERENCES revisions (canvas_id, revision_id)
        )
    ''')


def save_window(connection, window):
    connection.execute('''
        INSERT INTO color_windows (
            window_id, source_canvas_id, target_canvas_id, row_index,
            start_col, end_col, layer_policy, source_revision_id, target_revision_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (window.window_id, window.source_canvas_id, window.target_canvas_id,
          window.row, window.start_col, window.end_col, window.layer_policy,
          window.source_revision_id, window.target_revision_id))


def _window(row):
    return ColorWindow(
        row['window_id'], row['source_canvas_id'], row['target_canvas_id'],
        row['row_index'], row['start_col'], row['end_col'], row['layer_policy'],
        row['source_revision_id'], row['target_revision_id'],
    )


def find_window(connection, window_id):
    row = connection.execute('''
        SELECT * FROM color_windows WHERE window_id = ?
    ''', (window_id,)).fetchone()
    return None if row is None else _window(row)


def find_target_window(connection, canvas_id):
    row = connection.execute('''
        SELECT * FROM color_windows WHERE target_canvas_id = ?
    ''', (canvas_id,)).fetchone()
    return None if row is None else _window(row)


def find_source_window(connection, canvas_id):
    row = connection.execute('''
        SELECT * FROM color_windows WHERE source_canvas_id = ?
    ''', (canvas_id,)).fetchone()
    return None if row is None else _window(row)
