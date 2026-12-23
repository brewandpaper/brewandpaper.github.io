"""A headless browser for the layout tests (prompt 17d), with the standard library only: it finds Chrome, Chromium or
Edge on this computer, serves a built copy of the site from a local port, and drives the browser through its DevTools
protocol. Nothing is downloaded and nothing leaves the computer: the site's one request to another website,
Cloudflare Web Analytics' beacon (17m), is blocked, so a test run never fetches it or counts a visit. `find_browser()` returns None where there's no such
browser, and the layout tests skip themselves.

    with Browser(folder_with_the_built_site) as browser:
        browser.open("/", width=1280)
        widths = browser.js("[...document.querySelectorAll('.wrap')].map(e => e.getBoundingClientRect().width)")
        browser.screenshot(Path("home.png"))

The JavaScript here runs in the test's browser to measure the page. The site itself has none.
"""

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BLOCKED = ["*cloudflareinsights.com*"]        # 17m: the analytics beacon and where it reports
NAMES = ("chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge", "microsoft-edge")
PLACES = (("PROGRAMFILES", "Google/Chrome/Application/chrome.exe"),
          ("PROGRAMFILES(X86)", "Google/Chrome/Application/chrome.exe"),
          ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
          ("PROGRAMFILES(X86)", "Microsoft/Edge/Application/msedge.exe"),
          ("PROGRAMFILES", "Microsoft/Edge/Application/msedge.exe"))
MAC = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
       "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
       "/Applications/Chromium.app/Contents/MacOS/Chromium")


def find_browser() -> str | None:
    """The path of a browser that speaks the DevTools protocol, or None. SITE_TEST_BROWSER names one outright."""
    named = os.environ.get("SITE_TEST_BROWSER")
    if named:
        return named if Path(named).is_file() else None
    for variable, rest in PLACES:
        folder = os.environ.get(variable)
        if folder and (Path(folder) / rest).is_file():
            return str(Path(folder) / rest)
    for path in MAC:
        if Path(path).is_file():
            return path
    for name in NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):       # the tests' output stays readable
        pass

    def do_GET(self):
        self.server.seen.append(self.path)
        super().do_GET()


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        """A browser drops a connection when it leaves a page: that's not an error worth a traceback."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class Socket:
    """Just enough of a WebSocket client to talk to the browser: text frames, masked as a client's must be."""

    def __init__(self, url: str):
        host_port, path = url.removeprefix("ws://").split("/", 1)
        host, port = host_port.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        response = b""
        while b"\r\n\r\n" not in response:
            response += self.s.recv(4096)
        if b" 101 " not in response.split(b"\r\n")[0]:
            raise ConnectionError(response.decode(errors="replace"))
        self.buffer = response.split(b"\r\n\r\n", 1)[1]
        self.last = 0

    def _read(self, n: int) -> bytes:
        while len(self.buffer) < n:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise ConnectionError("the browser closed the connection")
            self.buffer += chunk
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out

    def send(self, text: str) -> None:
        data = text.encode()
        header = bytearray([0x81])
        if len(data) < 126:
            header.append(0x80 | len(data))
        elif len(data) < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", len(data))
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", len(data))
        mask = os.urandom(4)
        self.s.sendall(bytes(header) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def receive(self) -> str:
        message = b""
        while True:
            first, second = self._read(2)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read(8))[0]
            message += self._read(length)
            if first & 0x80:
                return message.decode()

    def call(self, method: str, **params) -> dict:
        self.last += 1
        self.send(json.dumps({"id": self.last, "method": method, "params": params}))
        while True:
            message = json.loads(self.receive())
            if message.get("id") == self.last:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})


class Browser:
    """A headless browser looking at the built site in `folder`, served from a local port."""

    def __init__(self, folder: Path, path: str | None = None):
        self.path = path or find_browser()
        if not self.path:
            raise FileNotFoundError("no Chrome, Chromium or Edge on this computer")
        self.server = Server(("127.0.0.1", 0), partial(Quiet, directory=str(folder)))
        self.server.seen = []           # every path asked for, in order
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.profile = tempfile.mkdtemp(prefix="site-test-browser-")
        self.process = subprocess.Popen(
            [self.path, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
             "--no-default-browser-check", "--disable-extensions", "--remote-debugging-port=0",
             f"--user-data-dir={self.profile}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.ws = Socket(self._page_socket())
            self.ws.call("Page.enable")
            self.ws.call("Network.enable")
            self.ws.call("Network.setBlockedURLs", urls=BLOCKED)
        except Exception:
            self.close()
            raise
        self.width = 0

    def _page_socket(self) -> str:
        port_file = Path(self.profile) / "DevToolsActivePort"       # the browser writes the port it chose here
        for _ in range(150):
            try:            # 17zf: on Windows the file can't be read while the browser is still writing it, so look again
                port = (port_file.read_text(encoding="utf-8").split() or [""])[0]
            except OSError:
                port = ""
            if port:
                try:
                    tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=5).read())
                    pages = [t for t in tabs if t.get("type") == "page"]
                    if pages:
                        return pages[0]["webSocketDebuggerUrl"]
                except OSError:
                    pass
            time.sleep(0.1)
        raise TimeoutError("the browser didn't start")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self) -> None:
        try:
            self.ws.call("Browser.close")
        except Exception:
            pass
        try:
            self.process.wait(timeout=5)
        except Exception:
            self.process.kill()
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.profile, ignore_errors=True)

    def js(self, expression: str):
        result = self.ws.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("exception", {}).get("description", str(result)))
        return result["result"].get("value")

    def open(self, path: str, width: int, height: int = 900, scale: float = 1, phone: bool = False,
             print_media: bool = False) -> None:
        """Load a page of the site at this width. `phone` is a touch screen the way a phone reports itself;
        `print_media` lays the page out as it would print."""
        self.width = width
        self.ws.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale,
                     mobile=phone)
        self.ws.call("Emulation.setTouchEmulationEnabled", enabled=phone)
        self.ws.call("Emulation.setEmulatedMedia", media="print" if print_media else "")
        self.ws.call("Page.navigate", url=self.base + path)
        for _ in range(200):
            if self.js("document.readyState") == "complete" and self.js("location.href").startswith(self.base):
                break
            time.sleep(0.05)
        self.js("document.fonts ? document.fonts.ready.then(() => true) : true")

    def fonts_drawing(self, selector: str) -> dict[str, int]:
        """The fonts that really draw the words of the first element `selector` finds, after unicode-range and the
        fallbacks, each with how many characters it draws (17n). Only the element's own words count, not its
        children's.

        17r: DevTools reports the fonts from the page's layout as it stands, and doesn't lay the page out first. Words
        a script has only just added (the debt calculator's answers) have no layout until the browser's next frame,
        so asking straight away sometimes got nothing back (the flaky calculator test). So the element is laid out
        first, as reading its size makes the browser do, and any font that starts loading is waited for."""
        self.js(f"""(() => {{
            const e = document.querySelector({json.dumps(selector)});
            if (e) e.getBoundingClientRect();
            return document.fonts.ready.then(() => {{ if (e) e.getBoundingClientRect(); return true; }}); }})()""")
        self.ws.call("DOM.enable")
        self.ws.call("CSS.enable")
        root = self.ws.call("DOM.getDocument", depth=0)["root"]["nodeId"]
        node = self.ws.call("DOM.querySelector", nodeId=root, selector=selector)["nodeId"]
        if not node:
            raise LookupError(f"nothing on the page matches {selector!r}")
        return {f["familyName"]: f["glyphCount"] for f in self.ws.call("CSS.getPlatformFontsForNode",
                                                                         nodeId=node)["fonts"]}

    def page_height(self) -> int:
        return round(self.js("document.documentElement.scrollHeight"))

    def fetched(self) -> list[str]:
        """Every path this browser has asked the site for since it started. A browser keeps what it has fetched, so
        for "what does a first visit fetch?" start a new Browser."""
        return list(self.server.seen)

    def read_to_the_bottom(self) -> None:
        """Scroll down the page a screen at a time, as a reader would, so pictures that load lazily load, and wait
        for them."""
        self.js("""(async () => {
            const step = window.innerHeight;
            for (let y = 0; y <= document.documentElement.scrollHeight; y += step) {
              window.scrollTo(0, y);
              await new Promise(r => setTimeout(r, 40));
            }
            const shown = [...document.images].filter(i => i.getClientRects().length);
            await Promise.all(shown.map(i => i.complete ? true : new Promise(r => { i.onload = i.onerror = r; })));
            window.scrollTo(0, 0);
            return true;
        })()""")

    def screenshot(self, target: Path, scale: float = 1) -> tuple[int, int]:
        """A picture of the whole page, top to bottom, with every lazy picture loaded."""
        self.js("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
        self.js("Promise.all([...document.images].map(i => i.complete ? true : new Promise(r => { i.onload = "
                "i.onerror = r; }))).then(() => true)")
        height = self.page_height()
        shot = self.ws.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                            clip=dict(x=0, y=0, width=self.width, height=height, scale=scale))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(shot["data"]))
        return self.width, height
