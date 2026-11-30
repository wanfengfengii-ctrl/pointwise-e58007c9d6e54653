from tests.support import MuralTestCase, fill, point


class PaintTests(MuralTestCase):
    def test_black_divider_limits_ordinary_fill(self):
        self.open_wall()
        line = self.apply('divider', point(2, 'black'))
        blue = self.apply('blue', fill(0, 'blue'))
        self.assertEqual((line['sequence'], blue['sequence']), (1, 2))
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': blue['revision_id'],
                                         'pixels': [['blue', 'blue', 'black', 'white', 'white']]})

    def test_fill_does_not_reach_cells_connected_only_diagonally(self):
        self.open_wall(rows=2, cols=2)
        self.apply('top-right', point(1, 'black'))
        self.apply('bottom-left', point(0, 'black', row=1))
        self.apply('blue', fill(0, 'blue'))
        self.assertEqual(self.picture()['pixels'], [['blue', 'black'], ['black', 'white']])

    def test_protected_background_cell_separates_fill(self):
        opened = self.open_wall(protected=[[0, 2]])
        self.assertEqual(opened['pixels'], [['white'] * 5])
        self.apply('blue', fill(0, 'blue'))
        self.assertEqual(self.picture()['pixels'], [['blue', 'blue', 'white', 'white', 'white']])

    def test_invalid_fill_does_not_consume_operation_id(self):
        initial = self.open_wall(protected=[[0, 2]])
        for edit in (fill(5, 'blue'), fill(2, 'blue'), fill(0, 'unknown'),
                     {'kind': 'fill', 'color': 'blue'}):
            with self.subTest(edit=edit):
                self.reject('/apply', {'canvas_id': 'wall', 'operation_id': 'fill', 'edit': edit})
                self.assertEqual(self.picture(), initial)
                self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM edit_receipts'), [(0,)])
        self.assertEqual(self.apply('fill', fill(0, 'blue'))['sequence'], 1)

    def test_out_of_bounds_point_leaves_no_revision_or_receipt(self):
        initial = self.open_wall()
        for edit in (point(5, 'blue'), point(-1, 'blue'), point(True, 'blue'), point(0, 'unknown')):
            with self.subTest(edit=edit):
                self.reject('/apply', {'canvas_id': 'wall', 'operation_id': 'paint', 'edit': edit})
                self.assertEqual(self.picture(), initial)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM revisions'), [(1,)])
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM edit_receipts'), [(0,)])
        self.assertEqual(self.apply('paint', point(0, 'blue'))['sequence'], 1)

    def test_protected_point_preserves_revision_and_receipts(self):
        self.open_wall(protected=[[0, 2]])
        prior = self.apply('valid', point(0, 'blue'))
        before = self.picture()
        self.reject('/apply', {'canvas_id': 'wall', 'operation_id': 'protected',
                               'edit': point(2, 'yellow')})
        self.assertEqual(self.picture(), before)
        self.assertEqual(self.stored_rows('SELECT operation_id FROM edit_receipts'), ['valid',] if False else [('valid',)])
        self.assertEqual(self.apply('valid', point(0, 'blue')), prior)

    def test_edit_retry_compares_effective_parameters(self):
        self.open_wall()
        first = self.apply('stroke', point(0, 'blue'))
        reordered = {'edit': {'color': 'blue', 'cell': [0, 0], 'kind': 'point'},
                     'operation_id': 'stroke', 'canvas_id': 'wall'}
        self.assertEqual(self.post('/apply', reordered), first)
        self.reject('/apply', dict(reordered, edit=point(0, 'green')), status=409, code='conflict')
        self.assertEqual(self.picture()['revision_id'], first['revision_id'])
        self.assertEqual(self.picture()['pixels'], [['blue', 'white', 'white', 'white', 'white']])
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM edit_receipts'), [(1,)])

    def test_retry_after_head_change_returns_first_revision(self):
        self.open_wall(cols=2)
        first = self.apply('A', point(0, 'blue'))
        latest = self.apply('B', point(1, 'green'))
        self.assertNotEqual(first['revision_id'], latest['revision_id'])
        self.assertEqual(self.apply('A', point(0, 'blue')), first)
        self.reject('/apply', {'canvas_id': 'wall', 'operation_id': 'A', 'edit': point(0, 'green')},
                    status=409, code='conflict')
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': latest['revision_id'],
                                         'pixels': [['blue', 'green']]})
        self.assertEqual(self.picture(revision_id=first['revision_id'])['pixels'], [['blue', 'white']])
