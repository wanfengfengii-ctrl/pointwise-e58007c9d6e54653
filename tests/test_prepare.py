import json

from tests.support import MuralTestCase, fill, point


class PrepareTests(MuralTestCase):
    def test_open_returns_readable_blank_first_revision(self):
        opened = self.open_wall()
        self.assertEqual(opened['canvas_id'], 'wall')
        self.assertGreater(opened['revision_id'], 0)
        self.assertEqual(opened['pixels'], [['white', 'white', 'white', 'white', 'white']])
        self.assertEqual(self.picture(), opened)
        self.assertEqual(self.picture(revision_id=opened['revision_id']), opened)

    def test_rejected_open_preserves_first_revision_and_leaves_no_partial_canvas(self):
        opened = self.open_wall()
        config = {'canvas_id': 'wall', 'rows': 1, 'cols': 2, 'background': 'white',
                  'palette': ['white', 'blue'], 'protected': []}
        self.reject('/open', config, status=409, code='conflict')
        invalid = (
            {'rows': 0}, {'cols': True}, {'protected': [[0, 2]]},
            {'protected': [[0]]}, {'background': 'unknown'}, {'palette': ['white', 'white']},
        )
        for index, override in enumerate(invalid):
            with self.subTest(override=override):
                body = dict(config, canvas_id=f'invalid-{index}')
                body.update(override)
                self.reject('/open', body)
                self.expect_missing('/view', canvas_id=body['canvas_id'])
        self.assertEqual(self.picture(), opened)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM revisions'), [(1,)])

    def test_point_preview_saves_draft_without_changing_formal_picture(self):
        first = self.open_wall()
        base = first['revision_id']
        proof = self.preview(base, point(0, 'blue'))
        self.assertEqual(proof['base_revision_id'], base)
        self.assertEqual(proof['pixels'], [['blue', 'white', 'white', 'white', 'white']])
        self.assertEqual(proof['changed_cells'], [[0, 0]])
        rows = self.stored_rows('''
            SELECT draft_id, base_revision_id, edit_json, pixels_json, changes_json FROM drafts
        ''')
        draft_id, saved_base, edit, pixels, changes = rows[0]
        self.assertEqual(len(rows), 1)
        self.assertEqual((draft_id, saved_base, json.loads(edit)), ('draft', base, point(0, 'blue')))
        self.assertEqual(json.loads(pixels), proof['pixels'])
        self.assertEqual(json.loads(changes), [[0, 0]])
        self.assertEqual(self.picture(), first)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM edit_receipts'), [(0,)])
        self.assertEqual(self.apply('first', point(0, 'blue'))['sequence'], 1)

    def test_historical_preview_uses_exact_basis_and_replaces_draft(self):
        first = self.open_wall(cols=2)
        self.preview(first['revision_id'], point(1, 'yellow'))
        blue = self.apply('blue', point(0, 'blue'))
        self.apply('yellow', point(0, 'yellow'))
        green = self.apply('green', point(1, 'green'))
        proof = self.preview(blue['revision_id'], point(0, 'blue'))
        self.assertEqual(proof['base_revision_id'], blue['revision_id'])
        self.assertEqual(proof['pixels'], [['blue', 'white']])
        self.assertEqual(proof['changed_cells'], [])
        rows = self.stored_rows('SELECT draft_id, base_revision_id FROM drafts')
        self.assertEqual(rows, [('draft', blue['revision_id'])])
        self.assertEqual(self.picture(), {'canvas_id': 'wall', 'revision_id': green['revision_id'],
                                          'pixels': [['yellow', 'green']]})
        self.assertEqual(self.picture(revision_id=blue['revision_id'])['pixels'], [['blue', 'white']])

    def test_invalid_preview_preserves_saved_draft_and_formal_state(self):
        first = self.open_wall()
        other = self.open_wall('other')
        self.preview(first['revision_id'], point(0, 'blue'))
        self.preview(other['revision_id'], point(0, 'green'), canvas_id='other')
        self.mural.reopen()
        before = self.stored_rows('SELECT * FROM drafts ORDER BY canvas_id, draft_id')
        self.assertEqual(len(before), 2)
        bad_edits = (
            (other['revision_id'], point(0, 'green')),
            (other['revision_id'] + 100, point(0, 'green')),
            (first['revision_id'], point(5, 'green')),
        )
        for revision, edit in bad_edits:
            with self.subTest(revision=revision, edit=edit):
                self.reject('/preview', {'canvas_id': 'wall', 'draft_id': 'draft',
                                         'base_revision_id': revision, 'edit': edit})
                self.assertEqual(self.stored_rows('SELECT * FROM drafts ORDER BY canvas_id, draft_id'), before)
                self.assertEqual(self.picture(), first)
        self.expect_missing('/view', canvas_id='wall', revision_id=other['revision_id'])

    def test_same_color_preview_has_no_changed_cells(self):
        self.open_wall(cols=1)
        blue = self.apply('blue', point(0, 'blue'))
        proof = self.preview(blue['revision_id'], point(0, 'blue'))
        self.assertEqual(proof['pixels'], [['blue']])
        self.assertEqual(proof['changed_cells'], [])
        self.assertEqual(self.picture()['revision_id'], blue['revision_id'])

    def test_fill_preview_lists_only_actual_changes_in_row_order(self):
        self.open_wall(rows=2, cols=3)
        self.apply('top-wall', point(1, 'black'))
        wall = self.apply('bottom-wall', point(1, 'black', row=1))
        proof = self.preview(wall['revision_id'], fill(0, 'blue', row=1))
        self.assertEqual(proof['pixels'], [['blue', 'black', 'white'], ['blue', 'black', 'white']])
        self.assertEqual(proof['changed_cells'], [[0, 0], [1, 0]])
        self.assertEqual(self.picture()['pixels'], [['white', 'black', 'white'], ['white', 'black', 'white']])
        self.assertEqual(self.picture()['revision_id'], wall['revision_id'])
