import socket
import os,sys,json,time,uuid,threading,subprocess,webbrowser,urllib.request,urllib.parse,hashlib,zipfile,shutil,re,secrets,tempfile,platform
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from patches import apply
ROOT=Path(__file__).resolve().parent; DATA=Path(os.environ.get('POKEDECK_DATA',str(ROOT/'data'))); DATA.mkdir(parents=True,exist_ok=True)
CAT=json.loads((ROOT/'catalog.json').read_text(encoding='utf8')); TOKEN=secrets.token_urlsafe(24); LOCK=threading.RLock(); JOBS={}; RUN={}; SERVER=None; FRIEND_SERVER=None
VERSION=json.loads((ROOT/'version.json').read_text(encoding='utf8'))['version']
UPDATE_CONFIG=DATA/'update-settings.json'; UPDATE_STATUS=DATA/'update-status.json'
def read_json(path,default):
 try:return json.loads(path.read_text(encoding='utf8'))
 except (OSError,ValueError):return default
def write_json(path,value):
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(path)
ONLINE=read_json(ROOT/'online.json',{})
# Stable local configuration can be supplied after publishing.
ONLINE.update({k:v for k,v in read_json(DATA/'online.json',{}).items() if v})
def mobile_info():
 addresses=['http://127.0.0.1:8765/mobile/']
 if FRIEND_SERVER and FRIEND_SERVER.server_address[0]=='0.0.0.0':
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.connect(('192.0.2.1',9));ip=sock.getsockname()[0]
   if ip and not ip.startswith('127.'):addresses.append(f'http://{ip}:8765/mobile/')
  except OSError:pass
 return dict(running=FRIEND_SERVER is not None,addresses=addresses if FRIEND_SERVER else [],lan=bool(FRIEND_SERVER and FRIEND_SERVER.server_address[0]=='0.0.0.0'),online=ONLINE.get('server',''))
def host_mobile(lan=False):
 global FRIEND_SERVER
 if FRIEND_SERVER:raise ValueError('Serveur déjà démarré ; redémarre le launcher pour changer le mode réseau.')
 from friends_server import H
 FRIEND_SERVER=ThreadingHTTPServer(('0.0.0.0' if lan else '127.0.0.1',8765),H)
 threading.Thread(target=FRIEND_SERVER.serve_forever,daemon=True).start()
 p=S['profile'];p['server']=p['server'] or 'http://127.0.0.1:8765';p['room']=p['room'] or secrets.token_hex(16);S['hostmobile']={'lan':lan};save()
 return mobile_info()
TOOLS={
 'mgba':dict(name='mGBA',repo='mgba-emu/mgba',asset=r'win64.*\.(7z|zip)$',exe='mgba.exe',url='https://mgba.io/downloads.html',desc='Game Boy, Color et Advance'),
 'melonds':dict(name='melonDS',repo='melonDS-emu/melonDS',asset=r'(?=.*(?:win|windows))(?=.*(?:x64|x86_64|amd64|64bit|win64))(?!.*arm).*\.zip$',exe='melonDS.exe',url='https://melonds.kuribo64.net/downloads.php',desc='Nintendo DS'),
 'xdelta':dict(name='xdelta3',repo='jmacd/xdelta',asset=r'windows-x86_64\.zip$',exe='xdelta3.exe',url='https://github.com/jmacd/xdelta/releases',desc='Patches Nintendo DS'),
 'other':dict(name='Émulateur 3DS',url='https://azahar-emu.org/',desc='Nintendo 3DS — import manuel'),
 'switch':dict(name='Émulateur Switch',url='https://luminescent.team/docs/installation/ryujinx',desc='Configuration manuelle pour les mods')}
DEFAULT=dict(games={},tools={},custom=[],profile=dict(name='Dresseur',id=uuid.uuid4().hex,secret=secrets.token_hex(24),server=ONLINE.get('server',''),room='',share=False))
try: S=json.loads((DATA/'state.json').read_text(encoding='utf8'))
except FileNotFoundError:S=DEFAULT
for k,v in DEFAULT.items():S.setdefault(k,v)
for k,v in DEFAULT['profile'].items():S['profile'].setdefault(k,v)
if ONLINE.get('server') and not S['profile'].get('server'):S['profile']['server']=ONLINE['server']
def save():
 with LOCK:
  tmp=DATA/'state.tmp';tmp.write_text(json.dumps(S,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(DATA/'state.json')
def games():return CAT+S['custom']
def game(i):return next(g for g in games() if g['id']==i)
def record(i):return S['games'].setdefault(i,{})
def toolpath(i):
 p=S['tools'].get(i,{}).get('path');return p if p and Path(p).is_file() else None
def emulator(g):return {'GB':'mgba','GBC':'mgba','GBA':'mgba','DS':'melonds','3DS':'other','Switch':'switch'}.get(g['platform'])
def request(url,body=None,timeout=20):
 data=json.dumps(body).encode() if body is not None else None
 return urllib.request.urlopen(urllib.request.Request(url,data=data,headers={'User-Agent':'PokeDeck/1.0','Accept':'application/json' if 'api.github.com' in url else '*/*','Content-Type':'application/json'}),timeout=timeout)
def release(spec):
 with request('https://api.github.com/repos/'+spec['repo']+'/releases/latest') as r: rel=json.load(r)
 candidates=[a for a in rel['assets'] if re.search(spec['asset'],a['name'],re.I)]
 if not candidates:raise ValueError('Aucune archive Windows compatible détectée. Utilise la source et importe le logiciel.')
 a=candidates[0];return rel,a
def download(url,target,job,digest=None):
 if urllib.parse.urlparse(url).scheme!='https':raise ValueError('Téléchargement HTTPS requis')
 h=hashlib.sha256();target.parent.mkdir(parents=True,exist_ok=True)
 try:
  with request(url,timeout=60) as r,target.open('wb') as f:
   total=int(r.headers.get('Content-Length') or 0);n=0
   while True:
    b=r.read(256*1024)
    if not b:break
    n+=len(b)
    if n>2*1024**3:raise ValueError('Archive trop volumineuse')
    h.update(b);f.write(b);job.update(progress=round(n/total*100) if total else 0,detail=f'{n/1024**2:.1f} Mo téléchargés')
  if digest and digest.lower().removeprefix('sha256:')!=h.hexdigest():raise ValueError('SHA-256 du téléchargement incorrect')
 except Exception:
  target.unlink(missing_ok=True);raise

def unpack(path,dest):
 dest.mkdir(parents=True,exist_ok=True)
 if path.suffix.lower()=='.zip':
  with zipfile.ZipFile(path) as z:
   if sum(x.file_size for x in z.infolist())>4*1024**3:raise ValueError('Archive trop volumineuse')
   for x in z.infolist():
    p=(dest/x.filename).resolve()
    if not p.is_relative_to(dest.resolve()) or (x.external_attr>>16)&0o170000==0o120000:raise ValueError('Archive non sûre')
   z.extractall(dest)
 elif path.suffix.lower()=='.7z':
  tar=shutil.which('tar'); seven=shutil.which('7z')
  if not seven and os.name=='nt':
   candidate=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'7-Zip'/'7z.exe';seven=str(candidate) if candidate.exists() else None
  # Only official, trusted project archives are accepted here. No shell invocation.
  cmd=[seven,'x','-y',f'-o{dest}',str(path)] if seven else [tar,'-xf',str(path),'-C',str(dest)] if tar else None
  if not cmd:raise ValueError('Extraction 7z indisponible : installe 7-Zip ou importe mGBA manuellement.')
  subprocess.run(cmd,check=True,capture_output=True,timeout=180)
 else:raise ValueError('Archive inconnue')
def find_exe(dest,name):
 files=[p for p in dest.rglob('*.exe') if p.name.lower()==name.lower()]
 if not files and name=='xdelta3.exe':files=[p for p in dest.rglob('*.exe') if p.name.lower().startswith('xdelta3')]
 if not files:raise ValueError(f'{name} introuvable dans l’archive')
 return files[0]
def install(i,spec,is_tool,job):
 rel,a=release(spec);job.update(detail='Téléchargement '+a['name'],version=rel['tag_name']); folder=DATA/('tools' if is_tool else 'native')/i
 with tempfile.TemporaryDirectory(dir=DATA) as td:
  tmp=Path(td);archive=tmp/a['name'];download(a['browser_download_url'],archive,job,a.get('digest'));job.update(detail='Extraction…');out=tmp/'out';unpack(archive,out);exe=find_exe(out,spec['exe']);relative=exe.relative_to(out)
  folder.mkdir(parents=True,exist_ok=True);target=folder/(re.sub(r'[^A-Za-z0-9._-]','_',rel['tag_name'])+'-'+uuid.uuid4().hex[:6]);shutil.move(str(out),target)
  with LOCK:
   rec=S['tools'].setdefault(i,{}) if is_tool else record(i)
   rec.update(path=str(target/relative),version=rel['tag_name']);save()
 job.update(progress=100,detail='Installation terminée')
def jobstart(i,fn):
 with LOCK:
  if JOBS.get(i,{}).get('state')=='running':raise ValueError('Opération déjà en cours')
  j=JOBS[i]=dict(state='running',progress=0,detail='Préparation…')
 def worker():
  try:fn(j);j.update(state='done',progress=100)
  except Exception as e:j.update(state='error',detail=str(e))
 threading.Thread(target=worker,daemon=True).start()
def pick(kind):
 if getattr(sys,'frozen',False):
  with tempfile.TemporaryDirectory(dir=DATA) as td:
   output=Path(td)/'selection.txt'
   p=subprocess.run([sys.executable,'--internal-picker',kind,str(output)],timeout=300)
   if p.returncode or not output.is_file():raise ValueError('Sélecteur de fichiers indisponible.')
   return output.read_text(encoding='utf8')
 p=subprocess.run([sys.executable,str(ROOT/'picker.py'),kind],capture_output=True,text=True,encoding='utf8',timeout=300)
 if p.returncode:raise ValueError('Sélecteur de fichiers indisponible. Utilise le champ chemin manuel.')
 return p.stdout.strip()
def pathval(v,extensions=None):
 p=Path(v).expanduser().resolve()
 if not p.is_file():raise ValueError('Fichier introuvable')
 if extensions and p.suffix.lower() not in extensions:raise ValueError('Type de fichier non compatible')
 return p
ROMEXT={'GB':{'.gb'},'GBC':{'.gbc','.gb'},'GBA':{'.gba'},'DS':{'.nds'},'3DS':{'.3ds','.cci','.cxi'},'Switch':{'.nsp','.xci'}}
def patchgame(g,d,j):
 src=pathval(d['base'],ROMEXT.get(g['platform']));i=g['id'];folder=DATA/'roms'/i;folder.mkdir(parents=True,exist_ok=True)
 if g.get('sha1') and hashlib.sha1(src.read_bytes()).hexdigest()!=g['sha1']:raise ValueError('ROM de base incorrecte : version USA propre requise (SHA-1)')
 with tempfile.TemporaryDirectory(dir=DATA) as td:
  temp=Path(td)
  if d.get('patch'):patch=pathval(d['patch'])
  elif g.get('direct'):
   patch=temp/'game.xdelta';download(g['direct'],patch,j)
  else:raise ValueError('Sélectionne le fichier patch du créateur')
  j.update(detail='Application du patch…');out=temp/('game'+src.suffix.lower());apply(src,patch,out,toolpath('xdelta') or shutil.which('xdelta3'))
  if not d.get('patch') and g.get('output_sha') and hashlib.sha256(out.read_bytes()).hexdigest()!=g['output_sha']:raise ValueError('Le résultat ne correspond pas au SHA-256 officiel')
  dest=folder/(i+src.suffix.lower());
  if dest.exists():shutil.copy2(dest,folder/(i+'-backup-'+str(time.time_ns())+src.suffix.lower()))
  shutil.move(str(out),str(dest))
  with LOCK:record(i).update(base_path=str(src),path=str(dest),version=g.get('version','patch local') if not d.get('patch') else 'patch local');save()
 j.update(detail='Jeu prêt')
def launch(g):
 i=g['id'];rec=record(i)
 if g['kind']=='web':webbrowser.open(g['url']);rec['last']=time.time();save();return
 p=pathval(rec.get('path',''))
 if g['kind']=='hack' or (g['kind']=='mod' and p.suffix.lower() in ROMEXT.get(g['platform'],set())):
  ep=toolpath(emulator(g));
  if not ep:raise ValueError('Installe ou importe l’émulateur dans Outils.')
  args=[ep,str(p)];cwd=str(Path(ep).parent)
 else:args=[str(p)];cwd=str(p.parent)
 with LOCK:
  if i in RUN:raise ValueError('Jeu déjà lancé')
  proc=subprocess.Popen(args,cwd=cwd);start=time.time();RUN[i]=(proc,start);rec['last']=start;rec['launches']=rec.get('launches',0)+1;save()
 def watch():
  proc.wait()
  with LOCK:
   rec['seconds']=rec.get('seconds',0)+int(time.time()-start);RUN.pop(i,None);save()
 threading.Thread(target=watch,daemon=True).start()
def state():
 with LOCK:
  return dict(version=VERSION,update=read_json(UPDATE_STATUS,{'message':'Vérification au prochain démarrage.'}),updateConfig=read_json(UPDATE_CONFIG,{'repo':ONLINE.get('repo',''),'enabled':True}),mobile=mobile_info(),catalog=games(),records={i:{**v,'ready':bool(v.get('path') and Path(v['path']).is_file())} for i,v in S['games'].items()},tools={i:{**v,**S['tools'].get(i,{}),'ready':bool(toolpath(i))} for i,v in TOOLS.items()},jobs=JOBS.copy(),running=list(RUN),profile={k:v for k,v in S['profile'].items() if k not in ('secret','id')})
def presence():
 p=S['profile'].copy()
 if not p.get('share'):return dict(friends=[],status='Partage désactivé')
 url=p['server'].rstrip('/');u=urllib.parse.urlparse(url)
 if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):raise ValueError('Adresse de serveur incorrecte')
 active=next(iter(RUN),None);title=game(active)['name'] if active else ''
 with request(url+'/presence',dict(room=p['room'],id=p['id'],secret=p['secret'],name=p['name'],game=title),timeout=6) as r:return json.load(r)
def action(d):
 a=d['action'];i=d.get('id');g=game(i) if i and a not in ('toolinstall','toolimport','toolsource','toolupdate') else None
 if a=='pick':return {'path':pick(d.get('kind','file'))}
 if a=='source':webbrowser.open(g['url'])
 elif a=='toolsource':webbrowser.open(TOOLS[i]['url'])
 elif a=='favorite':record(i)['favorite']=not record(i).get('favorite');save()
 elif a=='import':
  exts=ROMEXT.get(g['platform']) if g['kind']=='hack' else {'.exe'}|ROMEXT.get(g['platform'],set()) if g['kind']=='mod' else {'.exe'}
  p=pathval(d['path'],exts);record(i).update(path=str(p));save()
 elif a=='toolimport':S['tools'][i]=dict(path=str(pathval(d['path'],{'.exe'} if os.name=='nt' else None)));save()
 elif a=='toolinstall':jobstart('tool:'+i,lambda j:install(i,TOOLS[i],True,j))
 elif a=='install':jobstart(i,lambda j:install(i,g,False,j))
 elif a=='patch':jobstart(i,lambda j:patchgame(g,d,j))
 elif a=='play':launch(g)
 elif a=='forget':
  if i in RUN:raise ValueError('Ferme le jeu avant de le retirer')
  record(i).pop('path',None);record(i).pop('version',None);save()
 elif a=='folder':
  p=Path(record(i).get('path','')).parent if g else DATA
  if os.name=='nt':os.startfile(str(p))
  else:subprocess.Popen(['xdg-open',str(p)])
 elif a=='backup':
  p=pathval(record(i).get('path',''));dest=DATA/'backups'/i/time.strftime('%Y%m%d-%H%M%S');dest.mkdir(parents=True,exist_ok=True);n=0
  for f in p.parent.iterdir():
   if f.is_file() and (f.stem==p.stem or f.name.startswith(p.stem+'.')) and (f.suffix.lower() in {'.sav','.srm','.dsv','.rtc','.ss0','.ss1','.ss2','.ss3','.ss4','.ss5','.ss6','.ss7','.ss8','.ss9','.state'} or re.search(r'\.ml\d$',f.name)):
    shutil.copy2(f,dest/f.name);n+=1
  if i=='snap' and (p.parent/'saves').exists():shutil.copytree(p.parent/'saves',dest/'saves',dirs_exist_ok=True);n+=1
  if not n:raise ValueError('Aucune sauvegarde détectée près du jeu. Vérifie le dossier de sauvegarde de ton émulateur.')
  return {'message':f'{n} sauvegarde(s) copiée(s) : {dest}'}
 elif a=='custom':
  name=str(d['name']).strip()[:100];p=pathval(d['path']);ext=p.suffix.lower();plat=next((k for k,v in ROMEXT.items() if ext in v),'PC' if ext=='.exe' else None)
  if not name or not plat:raise ValueError('Nom ou fichier non pris en charge')
  ident='local-'+uuid.uuid4().hex[:12];S['custom'].append(dict(id=ident,name=name,platform=plat,base='Import personnel',desc='Jeu ajouté à ta bibliothèque.',url='',kind='fan' if plat=='PC' else 'hack',multi=''));record(ident)['path']=str(p);save()
 elif a=='profile':
  p=S['profile'];p.update(name=str(d.get('name','Dresseur')).strip()[:32] or 'Dresseur',server=str(d.get('server','')).strip()[:300],room=str(d.get('room','')).strip()[:100],share=bool(d.get('share')))
  if p['share'] and (len(p['room'])<12 or not p['server']):p['share']=False;save();raise ValueError('Adresse et code de groupe privé (12 caractères minimum) requis')
  save()
 elif a=='presence':return presence()
 elif a=='hostmobile':return {'message':'Serveur compagnon démarré.', 'mobile':host_mobile(bool(d.get('lan')))}
 elif a=='stopmobile':
  global FRIEND_SERVER
  if FRIEND_SERVER:FRIEND_SERVER.shutdown();FRIEND_SERVER.server_close();FRIEND_SERVER=None
  S.pop('hostmobile',None);save();return {'message':'Serveur compagnon arrêté.'}
 elif a=='updateconfig':
  repo=str(d.get('repo','')).strip();enabled=bool(d.get('enabled',True))
  if repo and not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('Format attendu : propriétaire/dépôt')
  write_json(UPDATE_CONFIG,{'repo':repo,'enabled':enabled});return {'message':'Réglages enregistrés. Vérification au prochain démarrage.'}
 elif a=='updates':
  def check(j):
   allspec=[(x['id'],x,record(x['id'])) for x in games() if x.get('repo') and record(x['id']).get('path')]+[('tool:'+k,v,S['tools'][k]) for k,v in TOOLS.items() if v.get('repo') and k in S['tools']]
   for k,s,r in allspec:
    try:
     rel,_=release(s);r['available']=rel['tag_name'] if rel['tag_name']!=r.get('version') else ''
    except Exception:continue
   save();j.update(detail='Vérification terminée (GitHub)')
  jobstart('updates',check)
 elif a=='quit':
  if RUN:raise ValueError('Ferme les jeux avant de quitter le launcher.')
  if any(j['state']=='running' for j in JOBS.values()):raise ValueError('Attends la fin des installations avant de quitter.')
  pass # The HTTP handler shuts down only after sending the response.
 else:raise ValueError('Action inconnue')
 return {'ok':True}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,status,data,mime='application/json'):
  if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data: https://magickappy.github.io https://raw.githubusercontent.com https://rainbowdevs.com https://p-insurgence.com https://images.squarespace-cdn.com https://www.sphericalice.com https://www.pokecommunity.com; connect-src 'self'; frame-ancestors 'none'");self.end_headers();self.wfile.write(data)
 def allowed(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
 def do_GET(self):
  if not self.allowed():return self.reply(403,{'error':'Host interdit'})
  path=urllib.parse.urlsplit(self.path).path
  if path=='/':return self.reply(200,(ROOT/'web/index.html').read_text(encoding='utf8').replace('__TOKEN__',TOKEN).encode(),'text/html; charset=utf-8')
  if path in ('/style.css','/app.js'):return self.reply(200,(ROOT/'web'/path[1:]).read_bytes(),'text/css' if path.endswith('css') else 'application/javascript')
  if path=='/api/state' and self.headers.get('X-PokeDeck')==TOKEN:return self.reply(200,state())
  self.reply(404,{'error':'Introuvable'})
 def do_POST(self):
  if not self.allowed() or self.headers.get('X-PokeDeck')!=TOKEN or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'):return self.reply(403,{'error':'Accès interdit'})
  try:
   n=int(self.headers.get('Content-Length',0));
   if n>65536:raise ValueError('Requête trop grande')
   d=json.loads(self.rfile.read(n));
   with LOCK:
    # File picker and remote presence should not block other requests.
    if d.get('action') not in ('pick','presence'):result=action(d)
    else:result=None
   if result is None:result=action(d)
   self.reply(200,result)
   if d.get('action')=='quit':
    self.wfile.flush();threading.Thread(target=SERVER.shutdown,daemon=True).start()
  except Exception as e:self.reply(400,{'error':str(e)})
def heartbeat():
 while True:
  try:presence()
  except Exception:pass
  time.sleep(60 if S['profile'].get('server','').startswith('https://') else 12)
def main():
 global SERVER
 SERVER=ThreadingHTTPServer(('127.0.0.1',0),Handler);url=f'http://127.0.0.1:{SERVER.server_port}/';print('PokeDeck : '+url,flush=True)
 if S.get('hostmobile') and not ONLINE.get('server'):
  try:host_mobile(bool(S['hostmobile'].get('lan')))
  except OSError:pass
 threading.Thread(target=heartbeat,daemon=True).start()
 if '--no-browser' not in sys.argv:
  edge=next((p for p in [Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe',Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Microsoft/Edge/Application/msedge.exe'] if p.is_file()),None)
  if edge:subprocess.Popen([str(edge),'--app='+url,'--window-size=1440,900'])
  else:webbrowser.open(url)
 try:SERVER.serve_forever()
 except KeyboardInterrupt:pass
 finally:
  SERVER.server_close()
  if FRIEND_SERVER:FRIEND_SERVER.shutdown();FRIEND_SERVER.server_close()
if __name__=='__main__':main()
