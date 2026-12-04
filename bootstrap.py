"""Stable entrypoint: install verified releases without modifying user data."""
import hashlib,json,os,re,shutil,subprocess,sys,tempfile,urllib.request,zipfile
from pathlib import Path
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('POKEDECK_DATA',str(BASE/'data'))).resolve()
DATA.mkdir(parents=True,exist_ok=True)
CONFIG=DATA/'update-settings.json'; STATUS=DATA/'update-status.json'; POINTER=DATA/'active-release.json'
REPO_RE=r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+'
VERSION_RE=r'v?(\d+)\.(\d+)\.(\d+)'
def read(p,default):
 try:return json.loads(p.read_text(encoding='utf-8'))
 except (OSError,ValueError):return default

def write(p,obj):
 p.parent.mkdir(parents=True,exist_ok=True); t=p.with_name(p.name+'.tmp');t.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');t.replace(p)

def version(v):
 m=re.fullmatch(VERSION_RE,str(v));return tuple(map(int,m.groups())) if m else (0,0,0)

def app_version(p):return read(p/'version.json',{}).get('version','0.0.0')

def current():
 name=read(POINTER,{}).get('folder',''); p=DATA/'releases'/name
 if re.fullmatch(r'\d+\.\d+\.\d+-[a-f0-9]{12}',name) and (p/'launcher.py').is_file() and (p/'friends_server.py').is_file() and version(app_version(p))>=version(app_version(BASE)):return p
 return BASE

def get(url):
 return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PokeDeck-updater/1','Accept':'application/vnd.github+json' if url.startswith('https://api.github.com/') else '*/*'}),timeout=15)

def stage(archive,tag,digest):
 if not re.fullmatch(r'[a-f0-9]{64}',digest):raise ValueError('SHA-256 absent ou invalide')
 h=hashlib.sha256()
 with archive.open('rb') as f:
  for b in iter(lambda:f.read(262144),b''):h.update(b)
 if h.hexdigest()!=digest:raise ValueError('SHA-256 incorrect : mise à jour refusée')
 releases=DATA/'releases';releases.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(dir=releases) as td:
  out=Path(td)/'app';out.mkdir()
  with zipfile.ZipFile(archive) as z:
   if sum(i.file_size for i in z.infolist())>100*1024**2:raise ValueError('Archive trop volumineuse')
   for i in z.infolist():
    p=(out/i.filename).resolve()
    if not p.is_relative_to(out.resolve()) or i.external_attr>>16&0o170000==0o120000:raise ValueError('Archive non sûre')
   z.extractall(out)
  if version(app_version(out))!=version(tag):raise ValueError('Version interne incohérente')
  for name in ['launcher.py','patches.py','friends_server.py','picker.py','catalog.json','web/index.html','web/app.js','web/style.css','mobile/index.html','mobile/app.js','mobile/sw.js','mobile/manifest.webmanifest']:
   if not (out/name).is_file():raise ValueError('Fichier manquant : '+name)
  for p in out.glob('*.py'):compile(p.read_bytes(),str(p),'exec')
  if not isinstance(json.loads((out/'catalog.json').read_text(encoding='utf8')),list):raise ValueError('Catalogue invalide')
  folder='.'.join(map(str,version(tag)))+'-'+digest[:12];target=releases/folder
  if not target.exists():shutil.move(str(out),target)
  previous=read(POINTER,{}).get('folder','');write(POINTER,{'folder':folder,'previous':previous})
 return target

def check():
 p=current();cfg=read(CONFIG,read(BASE/'online.json',{}));repo=cfg.get('repo','');status={'version':app_version(p),'message':'Aucun dépôt de mises à jour configuré.'}
 try:
  if not repo or not cfg.get('enabled',True):return p
  if not re.fullmatch(REPO_RE,repo):raise ValueError('Dépôt GitHub invalide')
  print('Recherche de mises à jour PokéDeck…',flush=True)
  with get('https://api.github.com/repos/'+repo+'/releases/latest') as r:rel=json.load(r)
  tag=rel['tag_name']
  if not re.fullmatch(VERSION_RE,tag):raise ValueError('Version de release non compatible')
  if version(read(POINTER,{}).get('blocked'))==version(tag):
   status['message']='Cette version a échoué au démarrage ; version locale conservée.';return p
  if version(tag)<=version(app_version(p)):
   status['message']='PokéDeck est à jour.';return p
  asset=next((x for x in rel['assets'] if x['name']=='PokeDeck-update.zip'),None)
  if not asset:raise ValueError('Archive de mise à jour absente')
  url=asset['browser_download_url'];prefix='https://github.com/'+repo+'/releases/download/'
  if not url.lower().startswith(prefix.lower()):raise ValueError('Source de téléchargement inattendue')
  digest=(asset.get('digest') or '').removeprefix('sha256:').lower()
  if not re.fullmatch(r'[a-f0-9]{64}',digest):raise ValueError('Empreinte GitHub SHA-256 absente')
  with tempfile.TemporaryDirectory(dir=DATA) as td:
   arc=Path(td)/'release.zip';n=0
   with get(url) as r,arc.open('wb') as f:
    for b in iter(lambda:r.read(262144),b''):
     n+=len(b)
     if n>100*1024**2:raise ValueError('Téléchargement trop volumineux')
     f.write(b)
   p=stage(arc,tag,digest)
  status.update(version=app_version(p),message='Mise à jour installée automatiquement.')
 except Exception as e:status['message']='Mise à jour indisponible : '+str(e)+' — version locale conservée.'
 finally:write(STATUS,status)
 return p

def main():
 p=check();env=dict(os.environ,POKEDECK_DATA=str(DATA),POKEDECK_BOOTSTRAP=str(BASE));script='friends_server.py' if '--friends' in sys.argv else 'launcher.py';args=[a for a in sys.argv[1:] if a!='--friends'];code=subprocess.call([sys.executable,str(p/script),*args],env=env,cwd=p)
 if code and p!=BASE and script=='launcher.py':
  # Revert pointer on a failed launch; never roll back user data.
  prev=read(POINTER,{}).get('previous','');write(POINTER,{'folder':prev,'previous':'','blocked':'v'+app_version(p)});write(STATUS,{'version':app_version(current()),'message':'Démarrage en erreur : version précédente réactivée au prochain lancement.'})
 return code
if __name__=='__main__':sys.exit(main())
