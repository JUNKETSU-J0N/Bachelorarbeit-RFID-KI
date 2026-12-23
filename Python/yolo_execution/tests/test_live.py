import copy
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live.recognition import Detection, ShelfGrid, Stabilizer, assign, ModelBundle
from live.backend import Backend, context

class RecognitionTests(unittest.TestCase):
    def test_incomplete_package_is_rejected_before_model_load(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError,'Unvollständiges'):
                ModelBundle(directory)
    def test_perspective_numbering_and_outside(self):
        grid=ShelfGrid([(0.1,.1),(.9,.2),(.8,.9),(.2,.8)],2,5)
        import cv2
        import numpy as np
        for slot in range(1,11):
            point=(((slot-1)%5+.5)/5,((slot-1)//5+.5)/2)
            projected=cv2.perspectiveTransform(np.float32([[point]]),grid.inverse)[0,0]
            self.assertEqual(grid.slot(*projected),slot)
        self.assertIsNone(grid.slot(0,0))

    def test_invalid_corners(self):
        for corners in [[],[(0,0),(1,1),(1,0),(0,1)],[(0,0)]*4,[(0,0),(0,1),(1,1),(1,0)]]:
            with self.assertRaises(ValueError): ShelfGrid(corners,2,5)

    def test_ambiguity_low_confidence_and_empty(self):
        grid=ShelfGrid([(0,0),(1,0),(1,1),(0,1)],1,3)
        mapping=[{'catalogue_id':102},{'catalogue_id':1}]
        result=assign([Detection((.01,.1,.15,.4),0,.95),Detection((.1,.1,.2,.4),1,.8),
                       Detection((.4,.1,.5,.4),0,.5)],grid,mapping,.6)
        self.assertIsNone(result[1]['colourId'])
        self.assertIsNone(result[2]['colourId'])
        self.assertIsNone(result[3])
        self.assertEqual(assign([Detection((.01,.1,.15,.4),0,.95)],grid,mapping,.6)[1]['colourId'],102)

    def test_stability_and_empty_have_separate_counts(self):
        stable=Stabilizer(3,5)
        item={'colourId':102,'confidence':.9}
        self.assertEqual(stable.update({1:item}),{})
        self.assertEqual(stable.update({1:item}),{})
        self.assertEqual(stable.update({1:item}),{1:item})
        for _ in range(4): self.assertEqual(stable.update({1:None}),{})
        self.assertEqual(stable.update({1:None}),{1:None})
        self.assertEqual(stable.update({1:item}),{})

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.state={'instanceId':'one','measurementSession':'session','mode':'ki','configuration':{'rows':1,'columns':3},'items':{},'manualSlots':[2]}
        self.writes=[]
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(owner.state).encode())
            def do_PUT(self):
                body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                owner.writes.append((self.path,body))
                self.send_response(200);self.end_headers();self.wfile.write(json.dumps(owner.state).encode())
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.backend=Backend('http://127.0.0.1:'+str(self.server.server_port))

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()

    def test_http_contract_protection_and_empty(self):
        item={'colourId':102,'confidence':.9}
        self.state['items']['3']={'colourId':1,'source':'ki','confidence':.9}
        self.assertTrue(self.backend.publish(context(self.state),{1:item,2:item,3:None}))
        self.assertEqual([p for p,_ in self.writes],['/api/shelf/slots/1','/api/shelf/slots/3'])
        self.assertEqual(self.writes[0][1],{'mode':'ki','measurementSession':'session','item':item})
        self.assertIsNone(self.writes[1][1]['item'])

    def test_old_context_and_inactive_mode_do_not_write(self):
        captured=context(self.state)
        for key,value in [('measurementSession','new'),('instanceId','two'),('mode','rfid')]:
            previous=self.state[key]; self.state[key]=value
            self.assertFalse(self.backend.publish(captured,{1:None}))
            self.state[key]=previous
        self.assertEqual(self.writes,[])

    def test_context_change_mid_batch_stops_next_slots(self):
        original=self.backend.request
        def request(path,body=None):
            result=original(path,body)
            if body is not None: self.state['measurementSession']='new'
            return result
        with patch.object(self.backend,'request',side_effect=request):
            self.assertFalse(self.backend.publish(context(self.state),{1:{'colourId':1,'confidence':.9},3:{'colourId':102,'confidence':.9}}))
        self.assertEqual(len(self.writes),1)

    def test_unchanged_confidence_and_stop_do_not_write(self):
        self.state['items']['1']={'colourId':1,'source':'ki','confidence':.9}
        self.backend.publish(context(self.state),{1:{'colourId':1,'confidence':.91}})
        self.assertEqual(self.writes,[])
        self.backend.publish(context(self.state),{3:{'colourId':1,'confidence':.9}},lambda:True)
        self.assertEqual(self.writes,[])

class UITests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from live.ui import LiveUI
        self.root=tk.Tk();self.root.withdraw()
        self.ui=LiveUI(self.root)
        self.ui.rows.set('1');self.ui.columns.set('3')
        self.ui.frames.set('1');self.ui.empty.set('1');self.ui.send.set(True)
        self.ui.apply_options()
        self.ui.corners=[(0,0),(1,0),(1,1),(0,1)]
        self.ui.apply_options()
        self.sent=[]

    def tearDown(self): self.ui.close()

    def loop(self, stale=False, change=False):
        import time
        import numpy as np
        owner=self
        class FakeCamera:
            error=''
            def __init__(self,*args): pass
            def snapshot(self): return time.monotonic()-(10 if stale else 0),np.zeros((100,300,3),dtype=np.uint8)
            def stop(self): pass
        class FakeModel:
            mapping=[{'catalogue_id':102,'name':'Macragge Blue'}]
            def __init__(self,*args): pass
            def predict(self,*args):
                if change:
                    with owner.ui.lock: owner.ui.generation+=1
                return [Detection((.01,.1,.25,.9),0,.9)]
        class FakeBackend:
            def __init__(self,*args): pass
            def state(self): return {'instanceId':'one','measurementSession':'session','mode':'ki','configuration':{'rows':1,'columns':3}}
            def publish(self,captured,items,stopped):
                if not stopped(): owner.sent.append(items)
                return True
        def emit(frame,text):
            if frame is not None: owner.ui.stop_event.set()
        with patch('live.ui.Camera',FakeCamera),patch('live.ui.ModelBundle',FakeModel),patch('live.ui.Backend',FakeBackend),patch.object(self.ui,'emit',side_effect=emit):
            self.ui.loop('unused',0,'cpu')

    def test_pipeline_maps_and_sends_stable_slot_values(self):
        self.loop()
        self.assertEqual(self.sent,[{1:{'colourId':102,'confidence':.9},2:None,3:None}])

    def test_old_frame_cannot_send(self):
        self.loop(stale=True)
        self.assertEqual(self.sent,[])

    def test_settings_change_during_inference_discards_result(self):
        self.loop(change=True)
        self.assertEqual(self.sent,[])

    def test_no_calibration_cannot_send(self):
        self.ui.corners=[];self.ui.apply_options()
        self.loop()
        self.assertEqual(self.sent,[])

if __name__=='__main__': unittest.main()
