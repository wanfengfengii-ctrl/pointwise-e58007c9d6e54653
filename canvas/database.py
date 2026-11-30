from contextlib import closing, contextmanager
import sqlite3


def open_database(path):
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    return connection


@contextmanager
def _transaction(connection, begin):
    connection.execute(begin)
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def read_transaction(connection):
    return _transaction(connection, 'BEGIN')


def write_transaction(connection):
    return _transaction(connection, 'BEGIN IMMEDIATE')


def initialize_database(path):
    from borrow.windows import init_window_schema
    from canvas.catalog import init_canvas_schema
    from edition.archive import init_edition_schema
    from edits.effects import init_edit_effect_schema
    from edits.receipts import init_edit_receipt_schema
    from picture.revisions import init_revision_schema
    from picture.undo_log import init_undo_schema
    from proof.drafts import init_draft_schema

    with closing(open_database(path)) as connection, write_transaction(connection):
        init_canvas_schema(connection)
        init_revision_schema(connection)
        init_draft_schema(connection)
        init_edit_receipt_schema(connection)
        init_edit_effect_schema(connection)
        init_undo_schema(connection)
        init_edition_schema(connection)
        init_window_schema(connection)
