"""Single-file Windows launcher. User data is never stored in the extraction directory."""
import os, sys, json, traceback, importlib.util, tempfile, threading, urllib.request, re
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
import bootstrap
# These modules are also collected explicitly by the Windows build.
import runpy

def bundle():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'app'

def pick_file(kind, output):
    filters={'rom':[('ROM','*.gba *.gb *.gbc *.nds *.3ds *.cci *.cxi *.nsp *.xci')], 'patch':[('Patch','*.bps *.ups *.ips *.xdelta *.vcdiff *.delta')], 'exe':[('Application','*.exe')], 'file':[('Jeu ou programme','*.gba *.gb *.gbc *.nds *.3ds *.cci *.cxi *.nsp *.xci *.exe')]}
    root=tk.Tk(); root.withdraw(); root.attributes('-topmost',True)
    try:
        selected=filedialog.askopenfilename(parent=root,title='PokéDeck — choisir un fichier',filetypes=filters.get(kind,[])+[('Tous les fichiers','*')])
        Path(output).write_text(selected,encoding='utf8')
    finally: root.destroy()

def data_folder():
    base=Path(os.environ['LOCALAPPDATA'])/'PokeDeck'
    base.mkdir(parents=True,exist_ok=True)
    config=base/'desktop-settings.json'
    if config.exists():
        folder=Path(json.loads(config.read_text(encoding='utf8'))['data'])
        if not folder.is_dir():raise RuntimeError('Le dossier de données enregistré est indisponible : '+str(folder))
        return folder
    adjacent=Path(sys.executable).resolve().parent/'data'
    folder=base/'data'
    if adjacent.is_dir() and (adjacent/'state.json').is_file():
        folder=adjacent
    elif not (folder/'state.json').is_file():
        root=tk.Tk();root.withdraw();root.attributes('-topmost',True)
        try:
            if messagebox.askyesno('PokéDeck','Utilises-tu déjà PokéDeck ?\\n\\nOui : sélectionne ton ancien dossier PokéDeck pour conserver tes jeux.\\nNon : démarre une nouvelle bibliothèque.',parent=root):
                selected=filedialog.askdirectory(parent=root,title='Choisir le dossier PokéDeck existant')
                if not selected:raise RuntimeError('Dossier non sélectionné. Relance PokéDeck pour réessayer.')
                p=Path(selected)
                if (p/'data'/'state.json').is_file():folder=p/'data'
                elif (p/'state.json').is_file():folder=p
                else:raise RuntimeError('Aucune bibliothèque existante trouvée dans ce dossier.')
        finally:root.destroy()
    folder.mkdir(parents=True,exist_ok=True)
    bootstrap.write(config,{'data':str(folder.resolve())})
    return folder.resolve()

def setup(base, data):
    os.environ['POKEDECK_DATA']=str(data)
    bootstrap.BASE=base;bootstrap.DATA=data
    bootstrap.CONFIG=data/'update-settings.json'
    bootstrap.STATUS=data/'update-status.json'
    bootstrap.POINTER=data/'active-release.json'

def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def load_launcher(app):
    sys.path.insert(0,str(app))
    for name in ('patches','friends_server'):
        load_module(name,app/(name+'.py'))
    return load_module('pokedeck_runtime',app/'launcher.py')

def run_desktop(app):
    """Own the native WebView2 window and keep the existing loopback API."""
    import ctypes
    import webview
    import webbrowser
    try:ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('PokeDeck.DexArchives')
    except Exception:pass
    app.SERVER=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
    url='http://127.0.0.1:'+str(app.SERVER.server_port)+'/'
    server_thread=threading.Thread(target=app.SERVER.serve_forever,daemon=True)
    server_thread.start()
    threading.Thread(target=app.heartbeat,daemon=True).start()
    try:
        if app.S.get('hostmobile') and not app.ONLINE.get('server'):
            try:app.host_mobile(bool(app.S['hostmobile'].get('lan')))
            except OSError:pass
        window=webview.create_window('PokéDeck — DEX Archives',url,width=1440,height=900,min_size=(900,600),background_color='#0b1417')
        def before_show():
            try:
                from System.Drawing import Icon
                window.native.Icon=Icon(str(Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'pokedeck.ico'))
            except Exception:pass
        def can_close():
            if app.RUN or any(j.get('state')=='running' for j in app.JOBS.values()):
                try:window.evaluate_js("toast('Ferme les jeux et attends la fin des installations avant de quitter.')")
                except Exception:pass
                return False
            return True
        def monitor():
            server_thread.join()
            try:window.destroy()
            except Exception:pass
        window.events.before_show+=before_show
        window.events.closing+=can_close
        try:
            webview.start(monitor,gui='edgechromium',private_mode=True)
        except Exception:
            # Fallback for systems where the WebView2 runtime is missing.
            webbrowser.open(url)
            server_thread.join()
    finally:
        if server_thread.is_alive():app.SERVER.shutdown()
        app.SERVER.server_close()
        if app.FRIEND_SERVER:
            app.FRIEND_SERVER.shutdown();app.FRIEND_SERVER.server_close()

def self_test(output):
    import webview
    assert callable(webview.create_window)
    with tempfile.TemporaryDirectory() as td:
        setup(bundle(),Path(td))
        app=load_launcher(bundle())
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            url='http://127.0.0.1:'+str(server.server_port)
            with urllib.request.urlopen(url+'/',timeout=10) as r: assert b'poke-token' in r.read()
            req=urllib.request.Request(url+'/api/state',headers={'X-PokeDeck':app.TOKEN})
            with urllib.request.urlopen(req,timeout=10) as r:
                state=json.load(r);assert len(state['catalog'])>=55;assert state['version']==bootstrap.app_version(bundle())
        finally:server.shutdown();server.server_close();t.join(timeout=3)
    Path(output).write_text('ok',encoding='utf8')

def main():
    if len(sys.argv)==4 and sys.argv[1]=='--internal-picker':
        pick_file(sys.argv[2],sys.argv[3]);return
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        self_test(sys.argv[2]);return
    data=data_folder()
    setup(bundle(),data)
    app=bootstrap.check()
    try:
        runtime=load_launcher(app)
        if '--browser' in sys.argv:runtime.main()
        else:run_desktop(runtime)
    except Exception:
        if app!=bundle():
            prev=bootstrap.read(bootstrap.POINTER,{}).get('previous','')
            bootstrap.write(bootstrap.POINTER,{'folder':prev,'previous':'','blocked':'v'+bootstrap.app_version(app)})
        raise

if __name__=='__main__':
    # Windowed PyInstaller applications have no console handles.
    if sys.stdout is None:sys.stdout=open(os.devnull,'w',encoding='utf8')
    if sys.stderr is None:sys.stderr=open(os.devnull,'w',encoding='utf8')
    try:main()
    except Exception as e:
        if '--self-test' in sys.argv:
            Path(sys.argv[-1]).write_text(traceback.format_exc(),encoding='utf8')
        elif '--internal-picker' not in sys.argv:
            try:
                root=tk.Tk();root.withdraw()
                messagebox.showerror('PokéDeck',str(e),parent=root);root.destroy()
            except Exception:pass
        sys.exit(1)
