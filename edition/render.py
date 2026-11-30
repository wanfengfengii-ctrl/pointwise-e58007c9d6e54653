import json

from picture.revisions import Revision


def render_artwork(revision: Revision) -> bytes:
    rows = revision.pixels
    artwork = {'rows': len(rows), 'cols': len(rows[0]), 'pixels': rows}
    return json.dumps(artwork, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
