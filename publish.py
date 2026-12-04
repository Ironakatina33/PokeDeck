"""Interactive first publication. Never reads or uploads user game data."""
import json,os,re,subprocess,sys,urllib.request,urllib.error,shutil,time
from pathlib import Path
import cloud_build,make_release
ROOT=Path(__file__).resolve().parent
CLOUD=ROOT/'cloud'

def command_line(args, windows=None):
 args=list(map(str,args));exe=shutil.which(args[0]) or args[0]
 if windows is None:windows=os.name=='nt'
 if windows and Path(exe).suffix.lower() in ('.cmd','.bat'):
  # The Node MSI installs npx.cmd next to node.exe and npm's JS entrypoint.
  # Invoke the actual executable: no cmd.exe, no double parsing of quotes.
  if Path(exe).stem.lower()=='npx':
   node=shutil.which('node.exe') or shutil.which('node')
   if not node:raise RuntimeError('Node.js introuvable. Relance le terminal après son installation.')
   candidates=[Path(exe).parent/'node_modules'/'npm'/'bin'/'npx-cli.js',Path(node).parent/'node_modules'/'npm'/'bin'/'npx-cli.js']
   cli=next((p for p in candidates if p.is_file()),None)
   if cli is None:raise RuntimeError('npx-cli.js introuvable. Répare Node.js LTS puis relance la publication.')
   return [node,str(cli),*args[1:]]
  raise RuntimeError('Commande Windows non prise en charge : '+exe)
 return [exe,*args[1:]]

def run(*args,cwd=ROOT,capture=False,check=True):
 args=command_line(args)
 p=subprocess.run(args,cwd=cwd,text=True,encoding='utf8' if capture else None,errors='replace' if capture else None,stdout=subprocess.PIPE if capture else None,check=check)
 return p.stdout.strip() if capture else p.returncode

def wr(*args,capture=False,check=True):return run('npx','--yes','wrangler@4',*args,cwd=CLOUD,capture=capture,check=check)
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf8')
USER_AGENT='PokeDeck-Publisher/2.0'
def get(url, payload=None):
 body=json.dumps(payload).encode('utf8') if payload is not None else None
 headers={'User-Agent':USER_AGENT,'Accept':'application/json'}
 if body is not None:headers['Content-Type']='application/json'
 req=urllib.request.Request(url,data=body,headers=headers)
 try:
  with urllib.request.urlopen(req,timeout=15) as r:return json.load(r)
 except (urllib.error.URLError,TimeoutError) as original:
  if isinstance(original,urllib.error.HTTPError) and original.code!=403:raise
  curl=shutil.which('curl.exe') if os.name=='nt' else shutil.which('curl')
  if not curl:raise
  print('Connexion Python impossible ; tentative avec curl (HTTPS vérifié).',flush=True)
  args=[curl,'--disable','--fail','--silent','--show-error','--connect-timeout','10','--max-time','20','--proto','=https','--user-agent',USER_AGENT,'--header','Accept: application/json']
  if body is not None:args+=['--header','Content-Type: application/json','--data-binary','@-']
  p=subprocess.run(args+[url],input=body,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  if p.returncode:raise RuntimeError('HTTPS Python : '+str(original)+' ; curl : '+p.stderr.decode('utf8',errors='replace')) from original
  return json.loads(p.stdout)
def verify_server(url, allow_manual=False):
 import secrets
 for attempt in range(3):
  try:
   if get(url+'/health').get('service')!='pokedeck':raise ValueError('Ce serveur ne répond pas comme PokéDeck')
   if not isinstance(get(url+'/snapshot',{'room':secrets.token_hex(16)}).get('friends'),list):raise ValueError('API indisponible')
   print('Vérification HTTPS et API réussie.',flush=True)
   return True
  except (urllib.error.URLError,TimeoutError,RuntimeError) as exc:
   if attempt==2:
    print('Vérification automatique impossible : '+str(exc),flush=True)
    if allow_manual:
     print('Ouvre '+url+'/health dans ton navigateur.\nLa réponse doit contenir {"service":"pokedeck","version":2}.\nLa publication GitHub peut continuer, mais les amis en ligne resteront à tester.')
     if input('As-tu vérifié cette réponse HTTPS dans ton navigateur ? Continuer sans test API complet ? [o/N] ').strip().lower() in ('o','oui'):
      print('Vérification manuelle confirmée ; test de présence NON validé.',flush=True)
      return False
    raise RuntimeError('Vérification HTTPS/API impossible. Détail : '+str(exc)) from exc
   print('Vérification temporairement impossible. Nouvelle tentative...',flush=True);time.sleep(2)
def main():
 print('1/4 — Connexion GitHub',flush=True)
 if run('gh','auth','status','--hostname','github.com',check=False):run('gh','auth','login','--hostname','github.com','--git-protocol','https','--web','--scopes','workflow')
 owner=run('gh','api','user','--jq','.login',capture=True)
 if not re.fullmatch(r'[A-Za-z0-9-]+',owner):raise ValueError('Compte GitHub non reconnu')
 repo=owner+'/PokeDeck'; print('Depot public cible : '+repo)
 if input('Publier le CODE SOURCE publiquement (pas les jeux ni sauvegardes) ? [o/N] ').lower()!='o':return 1
 run('gh','auth','setup-git')
 # Existing nonempty remote must be linked by a prior successful run, never overwrite unrelated code.
 remote_exists=run('gh','repo','view',repo,'--json','name',capture=True,check=False)!=''
 if remote_exists:
  remote=run('gh','repo','view',repo,'--json','visibility','--jq','.visibility',capture=True)
  if remote!='PUBLIC':raise ValueError('Le dépôt doit être public pour les mises à jour anonymes.')
  refs=run('git','ls-remote','--heads','https://github.com/'+repo+'.git',capture=True)
  if refs and not (ROOT/'.git').is_dir():raise ValueError('Dépôt déjà rempli. Clone-le avant de publier une nouvelle version ; aucun écrasement effectué.')
 else:run('gh','repo','create',repo,'--public','--description','Launcher communautaire Pokémon non officiel')
 print('2/4 — Cloudflare',flush=True)
 cfgpath=CLOUD/'wrangler.json'
 resume=cfgpath.is_file() and input('Le Worker est déjà déployé ? Reprendre sans recréer ni redéployer la base ? [O/n] ').strip().lower() in ('','o','oui')
 if not resume:
  wr('login')
  template=json.loads((CLOUD/'wrangler.template.json').read_text());cfgpath=CLOUD/'wrangler.json'
  # Discover existing DB first; avoid duplicate on a retry.
  rows=json.loads(wr('d1','list','--json',capture=True));db=next((x for x in rows if x.get('name')=='pokedeck'),None)
  if not db:
   wr('d1','create','pokedeck','--location','weur');rows=json.loads(wr('d1','list','--json',capture=True));db=next((x for x in rows if x.get('name')=='pokedeck'),None)
  if not db:raise ValueError('Base D1 introuvable')
  ident=db.get('uuid') or db.get('id');
  if not re.fullmatch(r'[a-fA-F0-9-]{36}',str(ident)):raise ValueError('Identifiant D1 incorrect')
  template['d1_databases'][0]['database_id']=ident;write(cfgpath,template)
  write(ROOT/'online.json',{'repo':repo,'server':''});cloud_build.build()
  wr('d1','execute','DB','--remote','--file','schema.sql','--yes')
  wr('deploy')
 url=input('Copie ici l’adresse HTTPS workers.dev affichée par Wrangler (sans /mobile/) : ').strip().rstrip('/')
 if not re.fullmatch(r'https://[a-zA-Z0-9.-]+\.workers\.dev',url):raise ValueError('Adresse workers.dev invalide')
 verify_server(url, allow_manual=resume)
 write(ROOT/'online.json',{'repo':repo,'server':url});cloud_build.build();wr('deploy')
 print('3/4 — Publication GitHub',flush=True)
 if not (ROOT/'.git').is_dir():
  run('git','init','-b','main');run('git','remote','add','origin','https://github.com/'+repo+'.git')
 origin=run('git','remote','get-url','origin',capture=True)
 if origin.lower().rstrip('/').removesuffix('.git')!='https://github.com/'+repo.lower():raise ValueError('Remote Git inattendu ; aucun push')
 paths=['.gitignore','.github','cloud/worker.mjs','cloud/schema.sql','cloud/wrangler.template.json','cloud/test_worker.mjs','cloud_build.py','online.json','publish.py','publication.ps1','Publier-PokeDeck.bat','make_release.py','bootstrap.py','Lancer-PokeDeck.bat','README.txt','LISEZ-MOI.txt','test_launcher.py','test_v11.py','test_online.py','catalog.json','build_catalog.py','launcher.py','patches.py','friends_server.py','picker.py','version.json','web','mobile','Serveur-amis.bat']
 run('git','add','--',*paths)
 # Reject unexpected staged files (including personal data) before any publication.
 staged=run('git','diff','--cached','--name-only',capture=True).splitlines()
 if any(not any(f==x or f.startswith(x+'/') for x in paths) for f in staged):raise ValueError('Fichiers inattendus dans le commit ; publication arrêtée')
 if staged:run('git','-c','user.name='+owner,'-c','user.email='+owner+'@users.noreply.github.com','commit','-m','PokéDeck Online Edition')
 run('git','push','-u','origin','HEAD:main')
 tag='v'+json.loads((ROOT/'version.json').read_text())['version']
 if run('gh','release','view',tag,'--repo',repo,check=False):
  # Release creation creates its tag on main; later releases can use the provided workflow.
  make_release.build(ROOT/'PokeDeck-update.zip');make_release.windows(ROOT/'PokeDeck-Windows.zip')
  run('gh','release','create',tag,'PokeDeck-update.zip','PokeDeck-Windows.zip','--repo',repo,'--target','main','--title','PokéDeck '+tag,'--notes','Online Edition — catalogue et présence.')
 else:print('Version déjà publiée : conserve les archives existantes. Incrémente version.json pour une nouvelle version.')
 print('4/4 — Configuration de ce PC',flush=True)
 data=ROOT/'data';data.mkdir(exist_ok=True);write(data/'update-settings.json',{'repo':repo,'enabled':True});write(data/'online.json',{'repo':repo,'server':url})
 print('SITE MOBILE : '+url+'/mobile/\nRELEASE : https://github.com/'+repo+'/releases/latest\nLance Lancer-PokeDeck.bat puis configure ton groupe.');return 0
if __name__=='__main__':
 try:sys.exit(main())
 except Exception as e:print('Publication interrompue :',e,file=sys.stderr);sys.exit(1)
