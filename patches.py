import struct,zlib,subprocess
from pathlib import Path

def apply(source,patch,output,xdelta=None):
 s=Path(source).read_bytes(); p=Path(patch).read_bytes(); out=Path(output)
 if p[:4]==b'BPS1' or p[:4]==b'UPS1':
  if len(p)<16: raise ValueError('Patch tronqué')
  checks=struct.unpack('<III',p[-12:]); crc=lambda b:zlib.crc32(b)&0xffffffff
  if crc(s)!=checks[0] or crc(p[:-4])!=checks[2]: raise ValueError('ROM de base incorrecte ou patch corrompu (CRC32)')
  pos=4
  def num():
   nonlocal pos
   v=0;shift=1
   while pos<len(p)-12:
    x=p[pos];pos+=1;v+=(x&127)*shift
    if x&128:return v
    shift<<=7;v+=shift
   raise ValueError('Patch tronqué')
  a,b=num(),num()
  if a!=len(s) or b>512*1024*1024: raise ValueError('Taille de ROM invalide')
  if p[:4]==b'BPS1':
   meta=num();pos+=meta;t=bytearray();sr=tr=0
   while len(t)<b:
    v=num();n=(v>>2)+1;mode=v&3
    if len(t)+n>b:raise ValueError('Patch hors limites')
    if mode==0:
     if len(t)+n>len(s):raise ValueError('Source hors limites')
     t.extend(s[len(t):len(t)+n])
    elif mode==1:
     if pos+n>len(p)-12:raise ValueError('Patch tronqué')
     t.extend(p[pos:pos+n]);pos+=n
    else:
     x=num();delta=-(x>>1) if x&1 else x>>1
     if mode==2:
      sr+=delta
      if sr<0 or sr+n>len(s):raise ValueError('Source hors limites')
      t.extend(s[sr:sr+n]);sr+=n
     else:
      tr+=delta
      if tr<0 or tr>=len(t):raise ValueError('Cible hors limites')
      for _ in range(n):t.append(t[tr]);tr+=1
    if len(t)>b or pos>len(p)-12:raise ValueError('Patch invalide')
  else:
   t=bytearray(s[:b]);t.extend(b'\0'*(b-len(t)));offset=0
   while pos<len(p)-12:
    offset+=num()
    while True:
     if pos>=len(p)-12:raise ValueError('Patch tronqué')
     x=p[pos];pos+=1
     if not x:offset+=1;break
     if offset>=max(a,b):raise ValueError('Patch hors limites')
     if offset<b:t[offset]=(s[offset] if offset<a else 0)^x
     offset+=1
  if len(t)!=b or crc(t)!=checks[1]:raise ValueError('Résultat du patch invalide')
 elif p[:5]==b'PATCH':
  t=bytearray(s);pos=5
  while p[pos:pos+3]!=b'EOF':
   if pos+5>len(p):raise ValueError('IPS tronqué')
   off=int.from_bytes(p[pos:pos+3],'big');n=int.from_bytes(p[pos+3:pos+5],'big');pos+=5
   if n: chunk=p[pos:pos+n];pos+=n
   else:
    n=int.from_bytes(p[pos:pos+2],'big');chunk=p[pos+2:pos+3]*n;pos+=3
   if len(chunk)!=n:raise ValueError('IPS tronqué')
   if off+n>len(t):t.extend(b'\0'*(off+n-len(t)))
   t[off:off+n]=chunk
  if len(p)==pos+6:
   n=int.from_bytes(p[pos+3:pos+6],'big');t=t[:n]+b'\0'*max(0,n-len(t))
 elif p[:3]==b'\xd6\xc3\xc4':
  if not xdelta:raise ValueError('Installe xdelta3 dans Outils avant ce patch.')
  subprocess.run([str(xdelta),'-d','-s',str(source),str(patch),str(out)],check=True,capture_output=True,timeout=300);return
 else:raise ValueError('Format non pris en charge : utilise le patcher du projet (BSP, etc.).')
 out.write_bytes(t)
