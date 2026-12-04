import hashlib,json,os,subprocess,sys,tempfile,threading,unittest,urllib.request,urllib.error,zipfile
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import bootstrap,make_release
from friends_server import H
class V11(unittest.TestCase):
 def test_update(self):
  with tempfile.TemporaryDirectory() as td:
   data=Path(td);archive=data/'release.zip';digest=make_release.build(archive)
   tag='v'+bootstrap.app_version(bootstrap.BASE)
   with patch.multiple(bootstrap,DATA=data,POINTER=data/'pointer.json'):
    keep=data/'state.json';keep.write_text('save unchanged')
    with self.assertRaises(ValueError):bootstrap.stage(archive,tag,'0'*64)
    with self.assertRaises(ValueError):bootstrap.stage(archive,'v999.0.0',digest)
    p=bootstrap.stage(archive,tag,digest);self.assertEqual(bootstrap.current(),p);self.assertEqual(keep.read_text(),'save unchanged')
    with zipfile.ZipFile(archive,'a') as z:z.writestr('../escape','bad')
    with self.assertRaises(ValueError):bootstrap.stage(archive,tag,hashlib.sha256(archive.read_bytes()).hexdigest())
    self.assertFalse((data/'escape').exists());self.assertEqual(bootstrap.current(),p)
 def test_mobile(self):
  server=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.serve_forever,daemon=True).start();base=f'http://127.0.0.1:{server.server_port}'
  def post(path,body):return json.load(urllib.request.urlopen(urllib.request.Request(base+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})))
  try:
   for path in ['/mobile/','/mobile/style.css','/mobile/app.js','/mobile/sw.js','/mobile/manifest.webmanifest','/mobile/icon-192.png','/mobile/icon-512.png','/mobile/catalog.json']:
    with urllib.request.urlopen(base+path) as r:self.assertEqual(r.status,200)
   with urllib.request.urlopen(base+'/mobile/catalog.json') as r:self.assertEqual(len(json.load(r)),55)
   code='mobile-test-private-room';post('/presence',dict(room=code,id='a'*32,secret='b'*48,name='Alex',game='Quetzal'))
   self.assertEqual(post('/snapshot',{'room':code})['friends'],[{'name':'Alex','game':'Quetzal','online':True}]);self.assertEqual(post('/snapshot',{'room':'other-private-room'})['friends'],[])
   with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(base+'/api/state')
  finally:server.shutdown();server.server_close()
if __name__=='__main__':unittest.main()
