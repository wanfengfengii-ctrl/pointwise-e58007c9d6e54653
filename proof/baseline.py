from dataclasses import dataclass

from canvas.catalog import Canvas, require_canvas
from picture.revisions import Revision, require_revision_id
from picture.views import PictureNotFound, view_picture


@dataclass(frozen=True)
class ProofBaseline:
    canvas: Canvas
    revision: Revision


def load_proof_baseline(connection, canvas_id, base_revision_id):
    canvas = require_canvas(connection, canvas_id)
    revision_id = require_revision_id(base_revision_id)
    try:
        revision = view_picture(connection, canvas.canvas_id, revision_id)
    except PictureNotFound as exc:
        raise ValueError('draft base must be a formal revision of the canvas') from exc
    return ProofBaseline(canvas, revision)
