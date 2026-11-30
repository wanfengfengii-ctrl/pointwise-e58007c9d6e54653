from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from canvas.database import open_database, read_transaction
from examples.demo import LocalMural


def point(column, color, row=0):
    return {'kind': 'point', 'cell': [row, column], 'color': color}


def fill(column, color, row=0):
    return {'kind': 'fill', 'seed': [row, column], 'color': color}


class MuralTestCase(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory(prefix='songqiao-test-'))
        self.mural = self.enterContext(LocalMural(Path(directory) / 'mural.sqlite3'))

    def post(self, path, body):
        status, result = self.mural.request('POST', path, body)
        self.assertEqual(status, 200, f'{path}: {result}')
        return result

    def get(self, path, **query):
        status, result = self.mural.request('GET', path, **query)
        self.assertEqual(status, 200, f'{path}: {result}')
        return result

    def reject(self, path, body, status=400, code='invalid_request'):
        actual_status, result = self.mural.request('POST', path, body)
        self.assertEqual(actual_status, status, result)
        self.assertEqual(set(result), {'error'}, result)
        self.assertEqual(result['error']['code'], code, result)
        return result

    def expect_missing(self, path, **query):
        status, result = self.mural.request('GET', path, **query)
        self.assertEqual(status, 404, result)
        self.assertEqual(result['error']['code'], 'not_found')

    def open_wall(self, canvas_id='wall', **options):
        body = {'canvas_id': canvas_id, 'rows': 1, 'cols': 5, 'background': 'white',
                'palette': ['white', 'black', 'blue', 'green', 'yellow'], 'protected': []}
        body.update(options)
        return self.post('/open', body)

    def picture(self, canvas_id='wall', revision_id=None):
        query = {'canvas_id': canvas_id}
        if revision_id is not None:
            query['revision_id'] = revision_id
        return self.get('/view', **query)

    def apply(self, operation_id, edit, canvas_id='wall'):
        return self.post('/apply', {'canvas_id': canvas_id, 'operation_id': operation_id, 'edit': edit})

    def undo(self, operation_id, target_id, canvas_id='wall'):
        return self.post('/undo', {'canvas_id': canvas_id, 'operation_id': operation_id,
                                   'target_id': target_id})

    def preview(self, revision_id, edit, draft_id='draft', canvas_id='wall'):
        return self.post('/preview', {'canvas_id': canvas_id, 'draft_id': draft_id,
                                      'base_revision_id': revision_id, 'edit': edit})

    def publish(self, revision_id, canvas_id='wall'):
        return self.post('/publish', {'canvas_id': canvas_id, 'revision_id': revision_id})

    def stored_rows(self, query, params=()):
        with closing(open_database(self.mural.database)) as connection:
            with read_transaction(connection):
                return [tuple(row) for row in connection.execute(query, params)]
