"""Build the exact archive expected by bootstrap.py; publish as a GitHub Release asset."""
import argparse,hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES=['launcher.py','patches.py','friends_server.py','picker.py','catalog.json','version.json','online.json']
def build(output):
 output=Path(output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
 files=[ROOT/f for f in FILES]+[p for folder in ('web','mobile') for p in (ROOT/folder).rglob('*') if p.is_file()]
 with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
  for p in files:z.write(p,p.relative_to(ROOT).as_posix())
 return hashlib.sha256(output.read_bytes()).hexdigest()
def windows(output):
 output=Path(output).resolve()
 files=[ROOT/f for f in FILES+['bootstrap.py','Lancer-PokeDeck.bat','LISEZ-MOI.txt']]+[p for folder in ('web','mobile') for p in (ROOT/folder).rglob('*') if p.is_file()]
 with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
  for p in files:z.write(p,'PokeDeck/'+p.relative_to(ROOT).as_posix())
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',default='PokeDeck-update.zip');p.add_argument('--tag');a=p.parse_args();v=json.loads((ROOT/'version.json').read_text())['version']
 if a.tag and a.tag.removeprefix('v')!=v:raise SystemExit('Tag différent de version.json')
 print('SHA256:',build(a.output))

 windows(ROOT/'PokeDeck-Windows.zip')
