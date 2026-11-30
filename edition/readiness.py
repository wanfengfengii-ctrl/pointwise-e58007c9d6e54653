from canvas.catalog import require_id
from picture.revisions import find_revision, require_revision_id


class PublicationSourceRejected(ValueError):
    pass


def select_revision_for_publication(connection, canvas_id, revision_id):
    canvas_id = require_id(canvas_id, 'canvas_id')
    revision_id = require_revision_id(revision_id)
    selected = find_revision(connection, canvas_id, revision_id)
    if selected is None:
        raise PublicationSourceRejected('publication requires a formal revision of the named canvas')
    return selected
