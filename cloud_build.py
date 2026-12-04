import json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def build():
 p=ROOT/'cloud'/'public';p.mkdir(exist_ok=True)
 shutil.copytree(ROOT/'mobile',p/'mobile',dirs_exist_ok=True)
 shutil.copy2(ROOT/'catalog.json',p/'mobile'/'catalog.json')
 shutil.copy2(ROOT/'online.json',p/'mobile'/'online.json')
 (p/'_headers').write_text('/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n  X-Frame-Options: DENY\n  Content-Security-Policy: default-src \'self\'; script-src \'self\'; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data:; connect-src \'self\'; frame-ancestors \'none\'; base-uri \'none\'\n/mobile/sw.js\n  Cache-Control: no-cache\n',encoding='utf8')
if __name__=='__main__':build()
