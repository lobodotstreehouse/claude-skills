"""Shared primitives: cookie extraction, persistent-context launcher."""
import tempfile, shutil
from pathlib import Path

try:
    from pycookiecheat import chrome_cookies
except ImportError as e:
    raise ImportError("pip install pycookiecheat") from e

from playwright.async_api import async_playwright

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def chrome_cookies_for(url: str) -> dict:
    return chrome_cookies(url)


def build_cookies_list(raw: dict, domains: list) -> list:
    return [{"name": n, "value": str(v), "domain": d, "path": "/",
             "secure": True, "httpOnly": False, "sameSite": "None"}
            for n, v in raw.items() for d in domains]


class _PlaywrightContext:
    """Launch a headful persistent-context Chrome with Zoho cookies preloaded."""

    def __init__(self, cookie_url: str, cookie_domains: list,
                 warmup_url: str, settle_ms: int = 8000):
        self.cookie_url = cookie_url
        self.cookie_domains = cookie_domains
        self.warmup_url = warmup_url
        self.settle_ms = settle_ms
        self._tmp = None
        self._pw = None
        self._ctx = None
        self.page = None

    async def __aenter__(self):
        self._tmp = tempfile.mkdtemp(prefix="zoho_sess_")
        self._pw = await async_playwright().start()
        self._ctx = await self._pw.chromium.launch_persistent_context(
            self._tmp, executable_path=CHROME, headless=False,
            args=["--no-first-run", "--no-default-browser-check"])
        self.page = self._ctx.pages[0] if self._ctx.pages else await self._ctx.new_page()
        await self._ctx.add_cookies(build_cookies_list(
            chrome_cookies_for(self.cookie_url), self.cookie_domains))
        self._attach_hooks()
        try:
            await self.page.goto(self.warmup_url, wait_until="domcontentloaded", timeout=30000)
        except Exception as e:
            # Zoho SPAs sometimes abort the initial nav to redirect internally; tolerate it
            if "ERR_ABORTED" not in str(e):
                raise
        await self.page.wait_for_timeout(self.settle_ms)
        return self

    def _attach_hooks(self):
        """Override in subclasses to attach request listeners for CSRF capture."""
        pass

    async def __aexit__(self, *exc):
        if self._ctx:
            await self._ctx.close()
        if self._pw:
            await self._pw.stop()
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)
