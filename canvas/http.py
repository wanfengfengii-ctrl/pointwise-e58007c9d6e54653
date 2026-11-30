import argparse
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import sqlite3
from urllib.parse import parse_qs, urlsplit

from canvas.catalog import RequestConflict
from canvas.database import initialize_database, open_database, read_transaction
from canvas.registration import open_canvas
from edition.publication import EditionNotFound, fetch_edition, publish_edition
from edition.readiness import PublicationSourceRejected
from borrow.admission import open_color_window
from edits.admission import apply_edit
from picture.views import PictureNotFound, view_picture
from picture.withdrawal import undo_edit
from proof.preview import preview_draft


POST_ROUTES = {
    '/open': (open_canvas, ('canvas_id', 'rows', 'cols', 'background', 'palette', 'protected')),
    '/preview': (preview_draft, ('canvas_id', 'draft_id', 'base_revision_id', 'edit')),
    '/apply': (apply_edit, ('canvas_id', 'operation_id', 'edit')),
    '/undo': (undo_edit, ('canvas_id', 'operation_id', 'target_id')),
    '/publish': (publish_edition, ('canvas_id', 'revision_id')),
    '/color-window': (open_color_window, ('window_id', 'source_canvas_id', 'target_canvas_id',
                                          'row', 'start_col', 'end_col')),
}
GET_ROUTES = {
    '/view': (view_picture, ('canvas_id',), ('revision_id',)),
    '/fetch': (fetch_edition, ('publication_id',), ()),
}


def _check_fields(values, required, optional=()):
    if not isinstance(values, dict):
        raise ValueError('request parameters must form an object')
    missing = set(required) - values.keys()
    extra = values.keys() - set(required) - set(optional)
    if missing:
        raise ValueError(f'missing fields: {", ".join(sorted(missing))}')
    if extra:
        raise ValueError(f'unexpected fields: {", ".join(sorted(extra))}')


def _query_params(query):
    values = {}
    for name, entries in parse_qs(query, keep_blank_values=True, strict_parsing=True,
                                  errors='strict').items():
        if len(entries) != 1:
            raise ValueError(f'{name} must be provided once')
        value = entries[0]
        if name in ('revision_id', 'publication_id'):
            if not value.isascii() or not value.isdecimal():
                raise ValueError(f'{name} must be a positive integer')
            value = int(value)
        values[name] = value
    return values


class MuralRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._dispatch('GET')

    def do_POST(self):
        self._dispatch('POST')

    def log_message(self, format, *args):
        # The caller receives the complete outcome in the JSON response.
        pass

    def _send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=True, separators=(',', ':')).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_error(self, status, code, message):
        self._send_json(status, {'error': {'code': code, 'message': message}})

    def _read_body(self):
        if self.headers.get_content_type() != 'application/json':
            raise ValueError('Content-Type must be application/json')
        lengths = self.headers.get_all('Content-Length', [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdecimal():
            raise ValueError('a single Content-Length is required')
        length = int(lengths[0])
        if length <= 0:
            raise ValueError('a JSON request body is required')
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError('request body ended before Content-Length')
        return json.loads(body.decode('utf-8'))

    def _dispatch(self, method):
        try:
            target = urlsplit(self.path)
            if method == 'GET':
                if target.path == '/ready' and not target.query:
                    self._send_json(200, {'ready': True})
                    return
                route = GET_ROUTES.get(target.path)
                if route is None:
                    self._send_error(404, 'not_found', 'unknown read path')
                    return
                action, required, optional = route
                values = _query_params(target.query)
                _check_fields(values, required, optional)
                with closing(open_database(self.server.database)) as connection:
                    with read_transaction(connection):
                        result = action(connection, **values)
            else:
                route = POST_ROUTES.get(target.path)
                if route is None:
                    self._send_error(404, 'not_found', 'unknown write path')
                    return
                if target.query:
                    raise ValueError('submit write parameters in the JSON body')
                action, required = route
                values = self._read_body()
                _check_fields(values, required)
                with closing(open_database(self.server.database)) as connection:
                    result = action(connection, **values)
        except RequestConflict as exc:
            self._send_error(409, 'conflict', str(exc))
        except (PictureNotFound, EditionNotFound) as exc:
            self._send_error(404, 'not_found', str(exc))
        except PublicationSourceRejected as exc:
            self._send_error(400, 'publication_source_rejected', str(exc))
        except (ValueError, OverflowError) as exc:
            self._send_error(400, 'invalid_request', str(exc))
        except (sqlite3.Error, RuntimeError):
            self._send_error(500, 'storage_failure', 'could not complete the request')
        else:
            self._send_json(200, result.to_payload())


class MuralServer(ThreadingHTTPServer):
    def __init__(self, database, port, *, host='127.0.0.1'):
        if host != '127.0.0.1':
            raise ValueError('the mural service only listens on 127.0.0.1')
        self.database = database
        super().__init__((host, port), MuralRequestHandler)


def serve(database, port=8000, *, host='127.0.0.1'):
    """Initialize the database and return a bound loopback server."""
    initialize_database(database)
    return MuralServer(database, port, host=host)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Run the Songqiao mural service')
    parser.add_argument('--db', required=True, help='path to the SQLite database')
    parser.add_argument('--host', choices=('127.0.0.1',), default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    with serve(args.db, args.port, host=args.host) as server:
        host, port = server.server_address
        print(f'Listening on http://{host}:{port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
