"""Optional real-browser smoke test using PySide6 QtWebEngine (not needed to build)."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_site import build

def wait_for(action, timeout=12000):
    loop = QEventLoop()
    result = []
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    def done(value):
        result.append(value)
        loop.quit()
    timer.start(timeout)
    action(done)
    if not result:
        loop.exec()
    timer.stop()
    if not result:
        raise TimeoutError("Browser callback timeout")
    return result[0]

def main():
    app = QApplication([])
    with TemporaryDirectory() as temp:
        base = Path(temp)
        build(base / "SYeShare")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(base)))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        profile = QWebEngineProfile()
        view = QWebEngineView()
        page = QWebEnginePage(profile, view)
        view.setPage(page)
        try:
            url = QUrl(f"http://127.0.0.1:{server.server_port}/SYeShare/")
            def load():
                def start(done):
                    view.loadFinished.connect(done)
                    view.load(url)
                ok = wait_for(start)
                view.loadFinished.disconnect()
                assert ok, "Page load failed"
            def js(code):
                return wait_for(lambda cb: page.runJavaScript(code, cb))
            def pause(ms=300):
                loop = QEventLoop()
                QTimer.singleShot(ms, loop.quit)
                loop.exec()
            view.resize(1440, 900)
            view.show()
            load()
            js("document.querySelectorAll('img').forEach(i=>i.loading='eager')")
            pause(600)
            desktop = json.loads(js("""JSON.stringify({width:innerWidth,scroll:document.documentElement.scrollWidth,columns:getComputedStyle(document.querySelector('.hero')).gridTemplateColumns,images:[...document.images].map(i=>i.complete&&i.naturalWidth>0),title:document.title})"""))
            assert desktop["width"] >= 1400 and desktop["scroll"] <= desktop["width"], desktop
            assert len(desktop["columns"].split()) == 2 and all(desktop["images"]), desktop
            before = js("document.documentElement.dataset.theme")
            js("document.getElementById('theme-toggle').click()")
            after = js("document.documentElement.dataset.theme")
            assert after in ("dark", "light") and after != before
            old = js("document.getElementById('lumi-message').textContent")
            js("document.getElementById('character-button').click()")
            new = js("document.getElementById('lumi-message').textContent")
            assert old != new
            js("document.getElementById('greet-button').click()")
            assert js("document.getElementById('lumi-message').textContent") != new
            if js("document.documentElement.dataset.motion") != "off":
                js("document.getElementById('motion-toggle').click()")
            assert js("document.getElementById('motion-toggle').getAttribute('aria-pressed')") == "true"
            assert js("getComputedStyle(document.querySelector('.meteor')).animationName") == "none"
            load()
            assert js("document.documentElement.dataset.theme") == after
            assert js("document.documentElement.dataset.motion") == "off"
            view.resize(390, 844)
            pause()
            mobile = json.loads(js("""JSON.stringify({width:innerWidth,scroll:document.documentElement.scrollWidth,columns:getComputedStyle(document.querySelector('.hero')).gridTemplateColumns,projects:getComputedStyle(document.querySelector('.project-grid')).gridTemplateColumns})"""))
            assert mobile["width"] == 390 and mobile["scroll"] <= mobile["width"], mobile
            assert len(mobile["columns"].split()) == 1 and len(mobile["projects"].split()) == 1, mobile
            print("Desktop:", desktop)
            print("Mobile:", mobile)
            print("Browser smoke: theme, persistence, motion, Lumi interaction, project subpath and assets PASS")
        finally:
            view.close()
            page.deleteLater()
            view.deleteLater()
            app.processEvents()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
