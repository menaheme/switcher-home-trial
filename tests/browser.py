"""Opens tests/page.html in a phone-sized headless browser. Nothing outside this repo's files can be reached.

Browser: on Windows the installed Edge, started here inside a job that Windows ends with this process, and driven over
its debugging port (Playwright's own Edge launch can hang when it closes). Elsewhere Playwright's Chromium.
Skipped when Playwright isn't installed. With PAGE_SHOTS=<folder> the tests save screenshots there.
"""

import mimetypes
import os
import shutil
import subprocess
import tempfile
import time
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BASE = "http://gui.test/"
EDGE = [os.path.join(os.environ.get(v, ""), "Microsoft", "Edge", "Application", "msedge.exe") for v in ("ProgramFiles(x86)", "ProgramFiles")]
_playwright = _browser = _edge = None


def _kill_with_us(process):
    """Put a suspended process in a kill-on-close job and resume it. Returns the job's handle."""
    import ctypes
    from ctypes import wintypes as w
    k32, ntdll = ctypes.WinDLL("kernel32"), ctypes.WinDLL("ntdll")
    k32.CreateJobObjectW.restype = w.HANDLE
    k32.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
    k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    ntdll.NtResumeProcess.argtypes = [w.HANDLE]
    limits = (ctypes.c_uint64 * 18)()   # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on 64-bit Windows
    limits[2] = 0x2000                  # LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    job = k32.CreateJobObjectW(None, None)
    ok = k32.SetInformationJobObject(job, 9, limits, ctypes.sizeof(limits)) and k32.AssignProcessToJobObject(job, int(process._handle))
    if not ok:
        process.kill()
        raise RuntimeError("couldn't put Edge in a job")
    ntdll.NtResumeProcess(int(process._handle))
    return job


def _end_job(job):
    import ctypes
    k32 = ctypes.WinDLL("kernel32")
    k32.TerminateJobObject(ctypes.c_void_p(job), 1)
    k32.CloseHandle(ctypes.c_void_p(job))


def _start_edge():
    exe = next((p for p in EDGE if os.path.isfile(p)), None)
    if not exe:
        raise unittest.SkipTest("Edge isn't installed")
    profile = tempfile.mkdtemp(prefix="page-test-")
    process = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                                "--remote-debugging-port=0", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x4)   # suspended
    job = _kill_with_us(process)
    for _ in range(200):
        try:
            with open(os.path.join(profile, "DevToolsActivePort"), encoding="ascii") as f:
                return process, profile, job, f"http://127.0.0.1:{int(f.readline())}"
        except (OSError, ValueError):
            time.sleep(0.1)
    _end_job(job)
    raise RuntimeError("Edge didn't open its debugging port")


def _start():
    global _playwright, _browser, _edge
    if sync_playwright is None:
        raise unittest.SkipTest("Playwright isn't installed")
    if _browser is None:
        if os.name == "nt":
            _edge = _start_edge()
        unittest.addModuleCleanup(_stop)
        _playwright = sync_playwright().start()
        _browser = _playwright.chromium.connect_over_cdp(_edge[3]) if _edge else _playwright.chromium.launch()
    return _browser


def _stop():
    global _playwright, _browser, _edge
    if _edge:
        process, profile, job, _ = _edge
        _end_job(job)
        process.wait(10)
        for _ in range(20):   # its helpers may hold files for a moment
            shutil.rmtree(profile, ignore_errors=True)
            if not os.path.exists(profile):
                break
            time.sleep(0.25)
    elif _browser:
        _browser.close()
    if _playwright:
        _playwright.stop()
    _playwright = _browser = _edge = None


def _serve(route):
    url = route.request.url
    if not url.startswith(BASE):
        return route.abort()
    path = os.path.normpath(os.path.join(ROOT, url[len(BASE):].split("?")[0]))
    if not path.startswith(ROOT + os.sep) or not os.path.isfile(path):
        return route.fulfill(status=404, body="not found")
    kind = "text/javascript" if path.endswith(".js") else mimetypes.guess_type(path)[0]
    with open(path, "rb") as f:
        route.fulfill(status=200, body=f.read(), headers={"content-type": f"{kind}; charset=utf-8"})


class PageTest(unittest.TestCase):
    def setUp(self):
        self.errors = []

    def tearDown(self):
        self.assertEqual(self.errors, [], "errors in the page")

    def open(self, home, now="2027-03-06T10:00:20+02:00"):
        """A new page with `home`. `now` is a Saturday."""
        context = _start().new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
                                       locale="en-US", timezone_id="Asia/Jerusalem", device_scale_factor=1)
        self.addCleanup(context.close)
        context.route("**/*", _serve)
        self.page = context.new_page()
        self.page.set_default_timeout(10000)
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", self._console)
        self.page.clock.install(time=now)
        self.page.goto(BASE + "tests/page.html")
        self.page.wait_for_function("window.P && !!customElements.get('switcher-home-trial-schedule')")
        self.js("w => FakeHA.start(w)", home.world())

    def _console(self, message):
        if message.type == "error" and "favicon" not in message.location.get("url", ""):
            self.errors.append(message.text)

    def js(self, code, arg=None):
        return self.page.evaluate(code, arg)

    def shot(self, name):
        folder = os.environ.get("PAGE_SHOTS")
        if folder:
            self.page.screenshot(path=os.path.join(folder, f"{name}.png"), full_page=True)
