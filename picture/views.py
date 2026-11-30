from canvas.catalog import require_id
from picture.revisions import find_current_revision, find_revision, require_revision_id


class PictureNotFound(LookupError):
    pass


def view_picture(connection, canvas_id, revision_id=None):
    canvas_id = require_id(canvas_id, 'canvas_id')
    if revision_id is None:
        revision = find_current_revision(connection, canvas_id)
    else:
        revision = find_revision(connection, canvas_id, require_revision_id(revision_id))
    if revision is None:
        if revision_id is None:
            raise PictureNotFound(f'canvas {canvas_id!r} was not found')
        raise PictureNotFound(f'revision {revision_id} was not found on canvas {canvas_id!r}')
    return revision
