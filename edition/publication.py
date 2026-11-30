from canvas.database import write_transaction
from edition.archive import find_edition, store_edition
from edition.readiness import select_revision_for_publication
from edition.render import render_artwork


class EditionNotFound(LookupError):
    pass


def publish_edition(connection, canvas_id, revision_id):
    with write_transaction(connection):
        revision = select_revision_for_publication(connection, canvas_id, revision_id)
        artwork = render_artwork(revision)
        return store_edition(connection, revision.canvas_id, revision.revision_id, artwork)


def fetch_edition(connection, publication_id):
    if type(publication_id) is not int or not 0 < publication_id <= 2**63 - 1:
        raise ValueError('publication_id must be a positive SQLite integer')
    edition = find_edition(connection, publication_id)
    if edition is None:
        raise EditionNotFound(f'publication {publication_id} was not found')
    return edition
