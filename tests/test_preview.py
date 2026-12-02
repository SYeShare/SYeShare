"""Check the local preview listener without opening the user's browser."""
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from queue import Queue, Empty
from threading import Thread
import urllib.request
import re
from scripts.build_site import ROOT

class PreviewTests(unittest.TestCase):
    def test_local_preview(self):
        with TemporaryDirectory() as tmp:
            proc=subprocess.Popen([sys.executable,"-B",str(ROOT/"scripts/build_site.py"),"--out",str(Path(tmp)/"site"),"--serve","--port","0"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
            lines=Queue()
            def read():
                for line in proc.stdout:
                    lines.put(line)
            reader=Thread(target=read,daemon=True)
            reader.start()
            try:
                url=None
                for _ in range(4):
                    try: line=lines.get(timeout=4)
                    except Empty: break
                    match=re.search(r"http://127\.0\.0\.1:[1-9][0-9]*/",line)
                    if match:
                        url=match.group(0)
                        break
                self.assertIsNotNone(url,"Preview did not bind")
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(url,timeout=4) as response:
                    self.assertEqual(response.status,200)
                    self.assertIn("Digital Atelier",response.read().decode("utf-8"))
                with opener.open(url+"assets/lumi/avatar.svg",timeout=4) as response:
                    self.assertIn(b"<svg",response.read())
            finally:
                if proc.poll() is None: proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.wait(timeout=5)
                reader.join(timeout=2)
                proc.stdout.close()
