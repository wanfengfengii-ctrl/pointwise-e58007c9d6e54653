from tests.support import MuralTestCase, fill, point


WINDOW = {
    'window_id': 'borrow-top', 'source_canvas_id': 'S', 'target_canvas_id': 'T',
    'row': 0, 'start_col': 0, 'end_col': 2,
}


class ColorWindowTests(MuralTestCase):
    def _two_walls(self, *, cols=2, protected_s=None, protected_t=None,
                   palette_s=None, palette_t=None):
        palette_s = palette_s or ['white', 'red', 'blue', 'green', 'yellow']
        palette_t = palette_t or ['white', 'red', 'blue', 'green', 'yellow']
        self.post('/open', {'canvas_id': 'S', 'rows': 1, 'cols': cols, 'background': 'white',
                            'palette': palette_s, 'protected': protected_s or []})
        self.post('/open', {'canvas_id': 'T', 'rows': 1, 'cols': cols, 'background': 'white',
                            'palette': palette_t, 'protected': protected_t or []})

    def _window(self, **overrides):
        body = dict(WINDOW)
        body.update(overrides)
        return self.post('/color-window', body)

    def test_opening_borrows_source_colors_beneath_local_pen_and_publishes_policy(self):
        self._two_walls()
        source = self.apply('red-base', fill(0, 'red'), canvas_id='S')
        old_blue = self.apply('old-blue', point(0, 'blue'), canvas_id='T')
        opened = self._window()
        self.assertEqual(set(opened), {'window_id', 'layer_policy',
                                       'source_revision_id', 'target_revision_id'})
        self.assertEqual(opened['layer_policy'], 'underlay')
        self.assertEqual(opened['source_revision_id'], source['revision_id'])
        self.assertNotEqual(opened['target_revision_id'], old_blue['revision_id'])
        self.assertEqual(self.picture('T'), {
            'canvas_id': 'T', 'revision_id': opened['target_revision_id'],
            'pixels': [['blue', 'red']]})

    def test_invalid_requests_return_400_and_keep_both_heads_intact(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        before_s = self.picture('S')
        before_t = self.picture('T')
        invalid_bodies = [
            dict(WINDOW, window_id='b1', end_col=3),                  # beyond the two cells
            dict(WINDOW, window_id='b2', row=1),                     # row outside
            dict(WINDOW, window_id='b3', start_col=1, end_col=1),    # empty strip
            dict(WINDOW, window_id='b4', start_col=-1, end_col=2),   # negative coordinate
            dict(WINDOW, window_id='b5', row=0.5),                   # non-integer coordinate
            dict(WINDOW, window_id='  '),                            # blank window id
            dict(WINDOW, window_id='b6', source_canvas_id='T',
                 target_canvas_id='T'),                              # same wall
            dict(WINDOW, window_id='b7', source_canvas_id='missing'),  # unknown wall
            dict(WINDOW, window_id='b8', end_col=4),                 # strip beyond cols
        ]
        for body in invalid_bodies:
            with self.subTest(body=body):
                self.reject('/color-window', body)
                self.assertEqual(self.picture('S'), before_s)
                self.assertEqual(self.picture('T'), before_t)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM color_windows'), [(0,)])

    def test_protected_strip_and_palette_mismatch_are_rejected(self):
        self._two_walls(protected_s=[[0, 1]])
        self.reject('/color-window', dict(WINDOW, window_id='p1'))
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM color_windows'), [(0,)])
        self.post('/open', {'canvas_id': 'U', 'rows': 1, 'cols': 2, 'background': 'white',
                            'palette': ['white', 'red'], 'protected': []})
        self.reject('/color-window', dict(WINDOW, window_id='p2', target_canvas_id='U'))
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM color_windows'), [(0,)])

    def test_same_window_id_replays_receipt_even_after_reopen(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        opened = self._window()
        self.assertEqual(self.post('/color-window', WINDOW), opened)
        self.mural.reopen()
        self.assertEqual(self.post('/color-window', WINDOW), opened)

    def test_changed_parameters_for_known_window_conflict(self):
        self._two_walls()
        self._window()
        self.reject('/color-window', dict(WINDOW, end_col=1), status=409, code='conflict')

    def test_each_wall_takes_part_in_only_one_window(self):
        self._two_walls()
        self.post('/open', {'canvas_id': 'U', 'rows': 1, 'cols': 2, 'background': 'white',
                            'palette': ['white', 'red', 'blue', 'green', 'yellow'],
                            'protected': []})
        self._window()
        # A second window touching either participating wall is a conflict.
        self.reject('/color-window', dict(WINDOW, window_id='again', target_canvas_id='U'),
                    status=409, code='conflict')
        self.reject('/color-window', dict(WINDOW, window_id='reverse',
                                          source_canvas_id='T', target_canvas_id='U'),
                    status=409, code='conflict')
        self.assertEqual(self.stored_rows('SELECT window_id FROM color_windows'),
                         [('borrow-top',)])

    def test_source_change_refreshes_target_only_when_visible_picture_changes(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        opened = self._window()
        head_after_open = self.picture('T')['revision_id']

        # A covered source cell changes but the target keeps a local pen there,
        # so the target head must not gain a new revision.
        blue_left = self.apply('blue-left', point(0, 'blue'), canvas_id='T')
        source_green = self.apply('green-source', point(0, 'green'), canvas_id='S')
        self.assertEqual(self.picture('T')['pixels'], [['blue', 'red']])
        self.assertEqual(self.picture('S')['revision_id'], source_green['revision_id'])
        self.assertEqual(self.picture('T')['revision_id'], blue_left['revision_id'])

        # Withdrawing the covering pen exposes the current source color and
        # must produce a fresh target revision.
        undone = self.undo('remove-blue', 'blue-left', canvas_id='T')
        self.assertNotEqual(undone['revision_id'], head_after_open)
        self.assertEqual(self.picture('T')['revision_id'], undone['revision_id'])
        self.assertEqual(self.picture('T')['pixels'], [['green', 'red']])

    def test_source_undo_couples_both_revisions_in_one_submission(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        opened = self._window()
        self.assertEqual(self.picture('T')['pixels'], [['red', 'red']])
        self.apply('green', point(0, 'green'), canvas_id='S')
        target_head = self.picture('T')['revision_id']
        self.assertEqual(self.picture('T')['pixels'], [['green', 'red']])
        source_undo = self.undo('remove-green', 'green', canvas_id='S')
        self.assertEqual(self.picture('S')['revision_id'], source_undo['revision_id'])
        new_target = self.picture('T')
        self.assertNotEqual(new_target['revision_id'], target_head)
        self.assertEqual(new_target['pixels'], [['red', 'red']])
        # Opening receipt still names the original opening revisions.
        self.assertEqual(self.post('/color-window', WINDOW), opened)

    def test_fill_uses_visible_borrowed_colors_and_keeps_coverage_after_source_undo(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        self._window()
        # Fill from the right cell which currently shows borrowed red.
        self.apply('yellow-fill', fill(1, 'yellow'), canvas_id='T')
        self.assertEqual(self.picture('T')['pixels'], [['yellow', 'yellow']])
        self.apply('green-source', point(0, 'green'), canvas_id='S')
        self.assertEqual(self.picture('T')['pixels'], [['yellow', 'yellow']])
        self.undo('remove-fill', 'yellow-fill', canvas_id='T')
        self.assertEqual(self.picture('T')['pixels'], [['green', 'red']])

    def test_same_color_local_pen_keeps_covering_after_source_withdrawal(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        self._window()
        self.apply('green-source', point(0, 'green'), canvas_id='S')
        self.apply('local-green', point(0, 'green'), canvas_id='T')
        self.undo('remove-source-green', 'green-source', canvas_id='S')
        self.assertEqual(self.picture('T')['pixels'], [['green', 'red']])
        self.undo('remove-local-green', 'local-green', canvas_id='T')
        self.assertEqual(self.picture('T')['pixels'], [['red', 'red']])

    def test_historical_revision_and_publication_keep_original_borrowed_picture(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        opened = self._window()
        opening_picture = self.picture('T', opened['target_revision_id'])
        edition = self.post('/publish', {'canvas_id': 'T',
                                         'revision_id': opened['target_revision_id']})
        self.apply('green-source', point(0, 'green'), canvas_id='S')
        self.assertEqual(self.picture('T')['pixels'], [['green', 'red']])
        # Historical view is frozen.
        self.assertEqual(self.picture('T', opened['target_revision_id']), opening_picture)
        self.assertEqual(self.picture('T', opened['target_revision_id'])['pixels'],
                         [['red', 'red']])
        # Archived edition keeps the original bytes and provenance.
        self.assertEqual(self.get('/fetch', publication_id=edition['publication_id']), edition)

    def test_conflict_leaves_heads_untouched(self):
        self._two_walls()
        self.apply('red', fill(0, 'red'), canvas_id='S')
        self._window()
        heads = (self.picture('S'), self.picture('T'))
        self.reject('/color-window', dict(WINDOW, end_col=1), status=409, code='conflict')
        self.reject('/color-window', dict(WINDOW, window_id='other',
                                          source_canvas_id='T', target_canvas_id='S'),
                    status=409, code='conflict')
        self.assertEqual((self.picture('S'), self.picture('T')), heads)
