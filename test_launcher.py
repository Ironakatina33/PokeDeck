import json,os,sys,tempfile,subprocess,urllib.request,re,time,zlib,struct,threading,unittest
from pathlib import Path
from patches import apply
from friends_server import H
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).parent

def num(n):
 out=bytearray()
 while True:
  x=n&127;n>>=7
  if not n:return bytes(out+bytes([x|128]))
  out.append(x);n-=1

def crc(x):return struct.pack('<I',zlib.crc32(x)&0xffffffff)
class Tests(unittest.TestCase):
 def test_patches(self):
  with tempfile.TemporaryDirectory() as d:
   s,p,o=[Path(d)/x for x in ('s','p','o')];s.write_bytes(b'abc');target=b'aZc'
   for data in [b'PATCH\0\0\1\0\1ZEOF', b'BPS1'+num(3)+num(3)+num(0)+num(0)+num(1)+b'Z'+num(0), b'UPS1'+num(3)+num(3)+num(1)+bytes([ord('b')^ord('Z'),0])]:
    if data[:4] in (b'BPS1',b'UPS1'):
     data+=crc(b'abc')+crc(target);data+=crc(data)
    p.write_bytes(data);apply(s,p,o);self.assertEqual(o.read_bytes(),target)
 def test_friends(self):
  server=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=server.serve_forever,daemon=True).start()
  def send(i,name,g):
   body=dict(room='test-private-room',id=str(i)*32,secret=str(i)*48,name=name,game=g)
   return json.load(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{server.server_port}/presence',data=json.dumps(body).encode())))
  try:
   self.assertEqual(send(1,'Alpha','Quetzal')['friends'],[]);self.assertEqual(send(2,'Beta','')['friends'][0]['game'],'Quetzal');self.assertEqual(send(1,'Alpha','')['friends'][0]['name'],'Beta')
  finally:server.shutdown();server.server_close()
 def test_http(self):
  with tempfile.TemporaryDirectory() as d:
   env=dict(os.environ,POKEDECK_DATA=d);p=subprocess.Popen([sys.executable,str(ROOT/'launcher.py'),'--no-browser'],stdout=subprocess.PIPE,text=True,env=env)
   try:
    url=p.stdout.readline().strip().split()[-1];html=urllib.request.urlopen(url).read().decode();token=re.search('name="poke-token" content="([^"]+)"',html)[1]
    def call(action=None,**kw):
     headers={'X-PokeDeck':token,'Content-Type':'application/json'};data=json.dumps(dict(action=action,**kw)).encode() if action else None
     return json.load(urllib.request.urlopen(urllib.request.Request(url+'api/'+('action' if action else 'state'),data=data,headers=headers)))
    self.assertEqual(len(call()['catalog']),55);call('favorite',id='boundless');self.assertTrue(call()['records']['boundless']['favorite'])
    src=Path(d)/'base.gba';src.write_bytes(b'abc');patch=Path(d)/'test.ips';patch.write_bytes(b'PATCH\0\0\1\0\1ZEOF');call('patch',id='unbound',base=str(src),patch=str(patch))
    for _ in range(40):
     j=call()['jobs']['unbound']
     if j['state']!='running':break
     time.sleep(.05)
    self.assertEqual(j['state'],'done');self.assertEqual(Path(call()['records']['unbound']['path']).read_bytes(),b'aZc');call('custom',name='Test',path=str(src));self.assertEqual(len(call()['catalog']),56)
    call('quit')
   finally:p.wait(timeout=5);p.stdout.close()
if __name__=='__main__':unittest.main()
