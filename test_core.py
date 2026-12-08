"""Synthetic checks; no personal screenshots, credentials or room history."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

_temporary=tempfile.TemporaryDirectory(prefix='sgs-test-')
os.environ['SGS_DATA_DIR']=_temporary.name

class CoreTests(unittest.TestCase):
    def test_room_inputs(self):
        from sgs_live import room_id
        self.assertEqual(room_id('123456'),'123456')
        self.assertEqual(room_id('https://live.bilibili.com/123456'),'123456')
        for value in ('https://example.org/123','https://live.bilibili.com.example.org/123','file:///test'):
            with self.assertRaises(ValueError):room_id(value)

    def test_confirmation_and_retention(self):
        from sgs_generals import GeneralReader
        reader=GeneralReader();box=[(10,10,30,90)];hit=[(0,'神司马懿',.96)]
        with patch('sgs_generals.time.monotonic',return_value=100):self.assertEqual(reader.confirm(box,hit)[1],[])
        with patch('sgs_generals.time.monotonic',return_value=101):self.assertEqual(reader.confirm(box,hit)[1][0][1],'神司马懿')
        with patch('sgs_generals.time.monotonic',return_value=115):
            self.assertEqual(reader.confirm([],[])[1][0][1],'神司马懿')
            self.assertTrue(reader.general_states['神司马懿']['remembered'])
        with patch('sgs_generals.time.monotonic',return_value=162):self.assertEqual(reader.confirm([],[])[1],[])

    def test_mode_keeps_special_variant(self):
        from sgs_modes import ModeTracker
        tracker=ModeTracker()
        self.assertEqual(tracker.observe(['奇技斗地主'])['mode'],'unknown')
        self.assertEqual(tracker.observe(['奇技斗地主'])['mode'],'qiji')
        for _ in range(3):tracker.observe(['斗地主'])
        self.assertEqual(tracker.status()['mode'],'qiji')

    def test_seed_contains_names_only(self):
        import sgs_catalog as catalog
        self.assertGreaterEqual(len(catalog.records),500)
        self.assertTrue(all(not skill.get('desc') for row in catalog.records.values() for skill in catalog.skills_for(row)))
        self.assertTrue(catalog.search_skills('制衡'))
        import sgs_related
        self.assertTrue(sgs_related.search_derived('极略'))

    def test_local_service_access_controls(self):
        from sgs_skill_lookup import app
        client=app.test_client()
        self.assertEqual(client.get('/api/health',base_url='http://127.0.0.1:18767').status_code,200)
        self.assertEqual(client.get('/api/health',base_url='http://example.org').status_code,403)
        self.assertEqual(client.post('/api/live/stop',base_url='http://127.0.0.1:18767',headers={'Origin':'https://example.org'}).status_code,403)
        response=client.get('/',base_url='http://127.0.0.1:18767')
        self.assertIn("connect-src 'self'",response.headers['Content-Security-Policy'])
        self.assertNotIn(b'<script src="https:',response.data)
        response.close()

    def test_horizontal_chat_name_needs_portrait(self):
        import numpy as np
        from sgs_generals import GeneralReader
        reader=GeneralReader()
        reader.text_boxes=[np.array([[10,100],[90,100],[90,125],[10,125]],dtype=float)]
        # A horizontal general name in a plain chat area must not reach OCR.
        self.assertEqual(reader.read_horizontal(np.zeros((360,640,3),dtype=np.uint8)),[])

    def test_static_scene_is_periodically_rechecked(self):
        import numpy as np
        from PIL import Image
        from sgs_generals import GeneralReader
        from unittest.mock import Mock
        reader=GeneralReader();reader.engine=Mock()
        reader.engine.text_det.return_value=(None,0)
        image=Image.new('RGB',(640,360),'black')
        with patch('sgs_generals.time.monotonic',return_value=100):reader.read(image)
        with patch('sgs_generals.time.monotonic',return_value=101):reader.read(image)
        self.assertEqual(reader.engine.text_det.call_count,1)
        with patch('sgs_generals.time.monotonic',return_value=104):reader.read(image)
        self.assertEqual(reader.engine.text_det.call_count,2)

    def test_name_variant_matches_index(self):
        from sgs_generals import GeneralReader
        self.assertEqual(GeneralReader().validate_name('麴义'),'麹义')

if __name__=='__main__':unittest.main()
