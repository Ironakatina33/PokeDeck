import sys,tkinter as tk
from tkinter import filedialog
r=tk.Tk();r.withdraw();r.attributes('-topmost',True)
k=sys.argv[1] if len(sys.argv)>1 else 'file'
filters={'rom':[('ROM','*.gba *.gb *.gbc *.nds *.3ds *.cci *.cxi *.nsp *.xci')],'patch':[('Patch','*.bps *.ups *.ips *.xdelta *.vcdiff *.delta')],'exe':[('Application','*.exe')],'file':[('Jeu ou programme','*.gba *.gb *.gbc *.nds *.3ds *.cci *.cxi *.nsp *.xci *.exe')]}
p=filedialog.askopenfilename(title='PokeDeck — choisir un fichier',filetypes=filters.get(k,[])+[('Tous les fichiers','*')]);r.destroy();sys.stdout.buffer.write(p.encode('utf8'))
