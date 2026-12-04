"""Private presence relay. Use on LAN or a private VPN, not open internet."""
import argparse,json,time,threading,re,hashlib,hmac
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parent
MOBILE={"/mobile/online.json":("online.json","application/json"),"/mobile/":("mobile/index.html","text/html; charset=utf-8"),"/mobile/style.css":("mobile/style.css","text/css"),"/mobile/app.js":("mobile/app.js","application/javascript"),"/mobile/sw.js":("mobile/sw.js","application/javascript"),"/mobile/manifest.webmanifest":("mobile/manifest.webmanifest","application/manifest+json"),"/mobile/icon-192.png":("mobile/icon-192.png","image/png"),"/mobile/icon-512.png":("mobile/icon-512.png","image/png"),"/mobile/catalog.json":("catalog.json","application/json")}
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
rooms={};lock=threading.Lock()
class H(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def send(self,status,data):
  self.reply(status,json.dumps(data,ensure_ascii=False).encode(),'application/json')
 def reply(self,status,b,mime):
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(b)
 def do_GET(self):
  path=urlsplit(self.path).path
  if path in ('/','/mobile'):
   self.send_response(302);self.send_header('Location','/mobile/');self.send_header('Content-Length','0');self.end_headers();return
  if path not in MOBILE:return self.send(404,{'error':'Not found'})
  f,m=MOBILE[path];self.reply(200,(ROOT/f).read_bytes(),m)
 def do_POST(self):
  try:
   if self.path not in ('/presence','/snapshot'):return self.send(404,{'error':'Not found'})
   origin=self.headers.get('Origin')
   if origin and urlsplit(origin).netloc!=self.headers.get('Host'):return self.send(403,{'error':'Origin forbidden'})
   if self.path=='/snapshot' and self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send(415,{'error':'JSON required'})
   n=int(self.headers.get('Content-Length',0));
   if not 0<n<4096:raise ValueError('Invalid request')
   d=json.loads(self.rfile.read(n));room=d['room']
   if not isinstance(room,str) or not 12<=len(room)<=100:raise ValueError('Invalid room')
   if self.path=='/snapshot':
    now=time.time();key=hashlib.sha256(room.encode()).hexdigest()
    with lock:friends=[dict(name=v['name'],game=v['game'] if now-v['seen']<45 else '',online=now-v['seen']<45) for v in rooms.get(key,{}).values() if now-v['seen']<86400]
    return self.send(200,{'friends':friends})
   ident=d['id'];secret=d['secret'];name=d['name'];game=d['game']
   if not all(isinstance(v,str) for v in (room,ident,secret,name,game)) or not 12<=len(room)<=100 or not re.fullmatch('[a-f0-9]{32}',ident) or not re.fullmatch('[a-f0-9]{48}',secret):raise ValueError('Invalid credentials')
   key=hashlib.sha256(room.encode()).hexdigest();now=time.time()
   with lock:
    for k in list(rooms):
     for uid in list(rooms[k]):
      if now-rooms[k][uid]['seen']>86400:del rooms[k][uid]
     if not rooms[k]:del rooms[k]
    if key not in rooms and len(rooms)>=128:raise ValueError('Server full')
    group=rooms.setdefault(key,{})
    if ident not in group and len(group)>=64:raise ValueError('Room full')
    if ident in group and not hmac.compare_digest(group[ident]['secret'],secret):return self.send(403,{'error':'Identity mismatch'})
    group[ident]=dict(secret=secret,name=name[:32],game=game[:100],seen=now)
    friends=[dict(name=v['name'],game=v['game'] if now-v['seen']<45 else '',online=now-v['seen']<45) for k,v in group.items() if k!=ident]
   self.send(200,dict(friends=friends,status='Connecté au groupe'))
  except Exception as e:self.send(400,{'error':str(e)})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8765);a=p.parse_args();print(f'PokeDeck Friends : {a.host}:{a.port} — réseau privé uniquement',flush=True);ThreadingHTTPServer((a.host,a.port),H).serve_forever()
