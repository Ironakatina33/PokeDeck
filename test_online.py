import json,unittest,subprocess,shutil,zipfile,tempfile
from pathlib import Path
import cloud_build,make_release
class Online(unittest.TestCase):
 def test_assets(self):
  cloud_build.build();p=Path('cloud/public/mobile');self.assertEqual(len(json.loads((p/'catalog.json').read_text())),55);self.assertTrue((p/'online.json').exists());self.assertTrue((p/'manifest.webmanifest').exists())
 def test_windows_package(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'win.zip';make_release.windows(p)
   with zipfile.ZipFile(p) as z:
    self.assertIn('PokeDeck/online.json',z.namelist());self.assertIn('PokeDeck/Lancer-PokeDeck.bat',z.namelist());self.assertFalse(any('/data/' in x for x in z.namelist()))
