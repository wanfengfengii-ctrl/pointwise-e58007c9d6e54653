import base64

from tests.support import MuralTestCase, point


class PublicationTests(MuralTestCase):
    def test_fixed_utf8_artwork_survives_edit_and_reopen(self):
        initial = self.open_wall(cols=2, background='白', palette=['白', '蓝'])
        published = self.publish(initial['revision_id'])
        number = published['publication_id']
        first = self.get('/fetch', publication_id=number)
        expected_bytes = '{"rows":1,"cols":2,"pixels":[["白","白"]]}'.encode('utf-8')
        self.assertEqual(first, published)
        self.assertEqual(base64.b64decode(first['artwork_base64'], validate=True), expected_bytes)
        later = self.apply('later', point(0, '蓝'))
        self.assertEqual(self.get('/fetch', publication_id=number), first)
        self.mural.reopen()
        restored = self.get('/fetch', publication_id=number)
        self.assertEqual(restored, first)
        self.assertEqual(restored['revision_id'], initial['revision_id'])
        self.assertEqual(base64.b64decode(restored['artwork_base64'], validate=True), expected_bytes)
        self.assertEqual(self.picture()['revision_id'], later['revision_id'])
        self.assertEqual(self.picture()['pixels'], [['蓝', '白']])

    def test_publish_uses_selected_historical_revision(self):
        self.open_wall(cols=2)
        blue = self.apply('blue', point(0, 'blue'))
        yellow = self.apply('yellow', point(0, 'yellow'))
        published = self.publish(blue['revision_id'])
        second = self.publish(blue['revision_id'])
        self.assertNotEqual(published['publication_id'], second['publication_id'])
        self.assertEqual(second['artwork_base64'], published['artwork_base64'])
        fetched = self.get('/fetch', publication_id=published['publication_id'])
        self.assertEqual(fetched['canvas_id'], 'wall')
        self.assertEqual(fetched['revision_id'], blue['revision_id'])
        self.assertEqual(base64.b64decode(fetched['artwork_base64'], validate=True),
                         b'{"rows":1,"cols":2,"pixels":[["blue","white"]]}')
        self.assertEqual(self.picture()['revision_id'], yellow['revision_id'])
        self.assertEqual(self.picture()['pixels'], [['yellow', 'white']])

    def test_unknown_publication_returns_not_found(self):
        self.expect_missing('/fetch', publication_id=1)
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM editions'), [(0,)])

    def test_cross_canvas_revision_cannot_be_published(self):
        first = self.open_wall('wall', cols=2)
        other = self.open_wall('other', cols=1, background='green')
        good = self.publish(first['revision_id'])
        self.reject('/publish', {'canvas_id': 'wall', 'revision_id': other['revision_id']},
                    code='publication_source_rejected')
        self.assertEqual(self.stored_rows('SELECT publication_id FROM editions'), [(good['publication_id'],)])
        self.assertEqual(self.get('/fetch', publication_id=good['publication_id']), good)
        self.assertEqual(self.picture(), first)

    def test_uncommitted_source_cannot_be_published(self):
        first = self.open_wall(cols=2)
        proof = self.preview(first['revision_id'], point(0, 'blue'))
        self.assertEqual(proof['pixels'], [['blue', 'white']])
        self.reject('/publish', {'canvas_id': 'wall', 'revision_id': first['revision_id'] + 1},
                    code='publication_source_rejected')
        self.reject('/publish', {'canvas_id': 'wall', 'revision_id': proof['draft_id']})
        self.assertEqual(self.stored_rows('SELECT COUNT(*) FROM editions'), [(0,)])
        self.assertEqual(self.picture(), first)
