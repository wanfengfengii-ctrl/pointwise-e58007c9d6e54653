import base64
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlencode

from canvas.http import serve


class LocalMural:
    def __init__(self, database):
        self.database = database
        self.server = None
        self.worker = None

    def start(self):
        server = serve(self.database, port=0)
        worker = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.02})
        try:
            worker.start()
        except BaseException:
            server.server_close()
            raise
        self.server = server
        self.worker = worker

    def stop(self):
        if self.server is None:
            return
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()
        self.server = None
        self.worker = None

    def reopen(self):
        self.stop()
        self.start()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.stop()

    def request(self, method, path, body=None, **query):
        if query:
            path += '?' + urlencode(query)
        headers = {}
        encoded = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            encoded = json.dumps(body, ensure_ascii=False).encode('utf-8')
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request(method, path, body=encoded, headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()


def load_five_cells():
    return json.loads(Path(__file__).with_name('five_cells.json').read_text(encoding='utf-8'))


def _expect(actual, expected, step):
    if actual != expected:
        raise AssertionError(f'{step}: expected {expected!r}, got {actual!r}')


def run_day(mural):
    sample = load_five_cells()
    canvas_id = sample['open']['canvas_id']

    def request(path, body=None, **query):
        method = 'GET' if body is None else 'POST'
        status, response = mural.request(method, path, body, **query)
        _expect(status, 200, f'{path} {response}')
        return response

    expected = {
        'blue': [['blue', 'blue', 'black', 'white', 'white']],
        'undo_black': [['blue', 'blue', 'white', 'white', 'white']],
        'green': [['blue', 'blue', 'green', 'green', 'green']],
        'undo_blue': [['white', 'white', 'green', 'green', 'green']],
    }
    actual = {}
    initial = request('/open', sample['open'])
    first = request('/view', canvas_id=canvas_id)
    _expect(first, initial, 'first formal revision')
    _expect(first['pixels'], [['white'] * 5], 'blank canvas')
    preview_body = dict(sample['preview'], base_revision_id=first['revision_id'])
    preview = request('/preview', preview_body)
    _expect(preview['pixels'], [['blue', 'white', 'white', 'white', 'white']], 'draft proof')
    _expect(preview['changed_cells'], [[0, 0]], 'draft difference')
    _expect(request('/view', canvas_id=canvas_id), first, 'proof leaves formal picture intact')

    def record(key, receipt):
        current = request('/view', canvas_id=canvas_id)
        _expect(current['revision_id'], receipt['revision_id'], f'{key} formal revision')
        actual[key] = current['pixels']
        _expect(actual[key], expected[key], key)

    request('/apply', sample['black'])
    blue = request('/apply', sample['blue'])
    record('blue', blue)
    record('undo_black', request('/undo', sample['undo_black']))
    green = request('/apply', sample['green'])
    record('green', green)
    record('undo_blue', request('/undo', sample['undo_blue']))

    published = request('/publish', {'canvas_id': canvas_id, 'revision_id': blue['revision_id']})
    mural.reopen()
    fetched = request('/fetch', publication_id=published['publication_id'])
    decoded = base64.b64decode(fetched['artwork_base64'], validate=True)
    retried = request('/apply', sample['green'])
    downstream = {
        'artwork': json.loads(decoded),
        'original_source': fetched['canvas_id'] == canvas_id and fetched['revision_id'] == blue['revision_id'],
        'edition_unchanged': fetched == published,
        'receipt_unchanged': retried == green,
        'head_unchanged': request('/view', canvas_id=canvas_id)['pixels'] == actual['undo_blue'],
    }
    downstream_expected = {
        'artwork': {'rows': 1, 'cols': 5, 'pixels': expected['blue']},
        'original_source': True,
        'edition_unchanged': True,
        'receipt_unchanged': True,
        'head_unchanged': True,
    }
    _expect(downstream, downstream_expected, 'fixed artwork and original receipt')
    print('POINTWISE_SCENARIO ' + json.dumps({
        'case_id': 'v10',
        'input': dict(sample, preview=preview_body),
        'expected': expected,
        'actual': actual,
        'downstream_expected': downstream_expected,
        'downstream_actual': downstream,
        'code_paths': ['edits/fill.py', 'edits/admission.py', 'picture/withdrawal.py',
                       'picture/revisions.py', 'edition/publication.py'],
        'oracle': '在五格纸样上标出黑线、左边两格和右边三格，逐笔手算撤笔后的格色，再与早期纸样和首次 HTTP 回执对照。',
    }, ensure_ascii=False, separators=(',', ':')))


def main():
    with TemporaryDirectory(prefix='songqiao-demo-') as directory:
        with LocalMural(Path(directory) / 'mural.sqlite3') as mural:
            run_day(mural)


if __name__ == '__main__':
    main()
