import base64

from examples.demo import load_five_cells
from tests.support import MuralTestCase, fill, point


class WithdrawalTests(MuralTestCase):
    def test_removing_top_stroke_reveals_earlier_overlap(self):
        self.open_wall(cols=2)
        self.apply('bottom', point(0, 'blue'))
        self.apply('top', point(0, 'yellow'))
        self.assertEqual(self.picture()['pixels'], [['yellow', 'white']])
        removed = self.undo('remove', 'top')
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': removed['revision_id'],
                                         'pixels': [['blue', 'white']]})

    def test_admission_order_wins_over_operation_id_order(self):
        self.open_wall(cols=2)
        self.apply('z_first', point(0, 'blue'))
        self.apply('a_second', point(0, 'yellow'))
        self.apply('m_top', point(0, 'green'))
        self.assertEqual(self.picture()['pixels'], [['green', 'white']])
        self.undo('undo-top', 'm_top')
        self.assertEqual(self.picture()['pixels'], [['yellow', 'white']])

    def test_same_color_edits_still_own_coverage(self):
        self.open_wall(cols=2)
        self.apply('blue', point(0, 'blue'))
        first_fill = self.apply('same-fill', fill(0, 'blue'))
        self.undo('undo-original', 'blue')
        self.assertEqual(self.picture()['pixels'], [['blue', 'white']])
        self.apply('same-point', point(0, 'blue'))
        self.undo('undo-fill', 'same-fill')
        self.assertEqual(self.picture()['pixels'], [['blue', 'white']])
        self.undo('undo-point', 'same-point')
        self.assertEqual(self.picture()['pixels'], [['white', 'white']])
        self.assertEqual(self.apply('same-fill', fill(0, 'blue')), first_fill)
        self.assertEqual(self.picture()['pixels'], [['white', 'white']])

    def test_undo_retry_and_new_request_for_withdrawn_target(self):
        self.open_wall(cols=2)
        self.apply('first', point(0, 'blue'))
        original = self.undo('split', 'first')
        latest = self.apply('second', point(1, 'green'))
        self.mural.reopen()
        self.assertEqual(self.undo('split', 'first'), original)
        self.reject('/undo', {'canvas_id': 'wall', 'operation_id': 'split', 'target_id': 'second'},
                    status=409, code='conflict')
        self.assertEqual(self.picture()['revision_id'], latest['revision_id'])
        again = self.undo('second-undo-id', 'first')
        self.assertNotEqual(again['revision_id'], latest['revision_id'])
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': again['revision_id'],
                                         'pixels': [['white', 'green']]})
        self.assertEqual(self.undo('split', 'first'), original)

    def test_missing_or_foreign_target_leaves_no_receipt(self):
        self.open_wall('other')
        self.apply('foreign', point(0, 'blue'), canvas_id='other')
        first = self.open_wall()
        for target in ('missing', 'foreign'):
            self.reject('/undo', {'canvas_id': 'wall', 'operation_id': 'remove', 'target_id': target})
            self.assertEqual(self.picture(), first)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM undo_receipts'), [(0,)])

    def test_rejected_undo_id_can_later_accept_a_real_target(self):
        self.open_wall()
        self.apply('stroke', point(1, 'green'))
        before = self.picture()
        self.reject('/undo', {'canvas_id': 'wall', 'operation_id': 'undo', 'target_id': 'absent'})
        self.assertEqual(self.picture(), before)
        undone = self.undo('undo', 'stroke')
        self.assertEqual(undone['target_id'], 'stroke')
        self.assertEqual(self.picture()['revision_id'], undone['revision_id'])
        self.assertEqual(self.picture()['pixels'], [['white'] * 5])

    def _start_five_cells(self):
        sample = load_five_cells()
        self.post('/open', sample['open'])
        self.post('/apply', sample['black'])
        blue = self.post('/apply', sample['blue'])
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': blue['revision_id'],
                                         'pixels': [['blue', 'blue', 'black', 'white', 'white']]})
        return sample, blue

    def _assert_scope(self, receipt, colors, stage):
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': receipt['revision_id'],
                                         'pixels': [colors]}, f'MURAL_FILL_SCOPE {stage}')

    def test_fill_scope_and_receipts_after_reopen(self):
        sample, blue = self._start_five_cells()
        published = self.publish(blue['revision_id'])
        first_fetch = self.get('/fetch', publication_id=published['publication_id'])
        self.assertEqual(first_fetch, published)
        original_bytes = b'{"rows":1,"cols":5,"pixels":[["blue","blue","black","white","white"]]}'
        self.assertEqual(base64.b64decode(first_fetch['artwork_base64'], validate=True), original_bytes)

        undo_black = self.post('/undo', sample['undo_black'])
        self._assert_scope(undo_black, ['blue', 'blue', 'white', 'white', 'white'], 'after black undo')
        green = self.post('/apply', sample['green'])
        self._assert_scope(green, ['blue', 'blue', 'green', 'green', 'green'], 'after green fill')
        self.mural.reopen()
        undo_blue = self.post('/undo', sample['undo_blue'])
        self._assert_scope(undo_blue, ['white', 'white', 'green', 'green', 'green'], 'after blue undo')

        self.assertEqual(self.post('/apply', sample['green']), green)
        self.reject('/apply', dict(sample['green'], edit=fill(4, 'yellow')), status=409, code='conflict')
        self._assert_scope(undo_blue, ['white', 'white', 'green', 'green', 'green'], 'after green retry')
        fetched = self.get('/fetch', publication_id=published['publication_id'])
        self.assertEqual(fetched['revision_id'], blue['revision_id'])
        self.assertEqual(fetched, first_fetch)
        self.assertEqual(base64.b64decode(fetched['artwork_base64'], validate=True), original_bytes)

    def test_fill_scope_reopen_before_first_undo(self):
        sample, blue = self._start_five_cells()
        self.mural.reopen()
        self.assertEqual(self.picture()['revision_id'], blue['revision_id'])
        undo_black = self.post('/undo', sample['undo_black'])
        self._assert_scope(undo_black, ['blue', 'blue', 'white', 'white', 'white'], 'reopened before black undo')
        green = self.post('/apply', sample['green'])
        self._assert_scope(green, ['blue', 'blue', 'green', 'green', 'green'], 'green fills opened right side')
        undo_blue = self.post('/undo', sample['undo_blue'])
        self._assert_scope(undo_blue, ['white', 'white', 'green', 'green', 'green'], 'green keeps original coverage')
