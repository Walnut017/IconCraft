"""Offline-only headless browser bridge for local HTML -> 2x/3x PNG & vector PDF rendering."""
from contextlib import contextmanager
from html.parser import HTMLParser
from importlib.util import find_spec
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

_BASE_FLAGS = [
    "--headless=new",
    "--disable-gpu",
    "--no-first-run",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-component-update",
    "--metrics-recording-only",
    "--host-resolver-rules=MAP * ~NOTFOUND",
]


def detect_browser() -> tuple[str, str | None]:
    """Locate a local browser binary strictly offline (never downloads binaries)."""
    explicit = os.environ.get("ICONCRAFT_BROWSER")
    if explicit:
        p = Path(explicit).expanduser()
        return ("custom", str(p)) if p.is_file() else ("none", None)

    roots = [
        os.environ.get("PROGRAMFILES", ""),
        os.environ.get("PROGRAMFILES(X86)", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    candidates: list[tuple[str, Path]] = []
    for root in roots:
        if root:
            candidates.append(("edge", Path(root) / "Microsoft/Edge/Application/msedge.exe"))
            candidates.append(("chrome", Path(root) / "Google/Chrome/Application/chrome.exe"))

    candidates.extend([
        ("edge", Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")),
        ("chrome", Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")),
        ("chrome", Path("/Applications/Chromium.app/Contents/MacOS/Chromium")),
    ])

    for name in ("microsoft-edge", "microsoft-edge-stable", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        executable = shutil.which(name)
        if executable:
            candidates.append(("edge" if "edge" in name else "chrome", Path(executable)))

    for kind, path in candidates:
        if path.is_file():
            return kind, str(path)

    if find_spec("playwright"):
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                executable = Path(pw.chromium.executable_path)
                if executable.is_file():
                    return "playwright", str(executable)
        except Exception:
            pass
    return "none", None


def _is_allowed_local_url(url: str) -> bool:
    """Permit only strictly local file:// and inline data: URLs; block all network schemes."""
    lower = url.lower()
    return lower.startswith("file://") or lower.startswith("data:")


@contextmanager
def browser_session():
    kind, executable = detect_browser()
    if not executable or not find_spec("playwright"):
        raise RuntimeError("Local browser automation unavailable; use svg-fallback")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=executable,
            headless=True,
            args=_BASE_FLAGS[1:],
        )
        try:
            yield browser
        finally:
            browser.close()


class _RejectActiveContent(HTMLParser):
    def handle_starttag(self, tag, attrs):
        attrs_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t in ("script", "iframe", "object", "embed", "base") or any(k.startswith("on") for k in attrs_map):
            raise ValueError("Standalone browser rendering requires passive HTML")
        if t == "meta" and attrs_map.get("http-equiv", "").lower() == "refresh":
            raise ValueError("Meta refresh is not allowed")


def _render_cli(path: Path, executable: str, png_path, pdf_path, width: int, height: int | None, scale: int) -> dict:
    """CLI fallback when Chrome/Edge is installed without Playwright."""
    source = path.read_text(encoding="utf8")
    _RejectActiveContent().feed(source)
    csp = (
        "default-src 'none'; img-src file: data:; style-src 'unsafe-inline' file:; "
        "font-src file: data:; script-src 'unsafe-inline'; connect-src 'none'; "
        "frame-src 'none'; object-src 'none'"
    )
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        base = path.parent.as_uri() + "/"
        prefix = f'<meta http-equiv="Content-Security-Policy" content="{csp}"><base href="{base}">'
        document = folder / "page.html"
        injected = (
            re.sub(r"(?i)<head[^>]*>", lambda m: m.group(0) + prefix, source, count=1)
            if re.search(r"(?i)<head[^>]*>", source)
            else prefix + source
        )
        flags = [
            *_BASE_FLAGS,
            "--no-sandbox",
            "--proxy-server=http://127.0.0.1:9",
            "--proxy-bypass-list=<-loopback>",
            "--user-data-dir=" + str(folder / "profile"),
            f"--force-device-scale-factor={scale}",
        ]
        if height is None:
            measure = (
                injected
                + "<script>document.documentElement.setAttribute('data-iconcraft-height',document.documentElement.scrollHeight)</script>"
            )
            document.write_text(measure, encoding="utf8")
            result = subprocess.run(
                [executable, *flags, f"--window-size={width},200", "--dump-dom", document.as_uri()],
                capture_output=True,
                timeout=45,
                check=True,
            )
            match = re.search(rb'data-iconcraft-height="(\d+)"', result.stdout)
            if not match:
                raise RuntimeError("Unable to measure document height with the local browser")
            height = max(1, int(match.group(1)))

        document.write_text(injected, encoding="utf8")
        common = [executable, *flags, f"--window-size={width},{height}"]
        if png_path:
            subprocess.run(
                [*common, "--hide-scrollbars", f"--screenshot={Path(png_path).resolve()}", document.as_uri()],
                capture_output=True,
                timeout=90,
                check=True,
            )
        if pdf_path:
            document.write_text(
                injected + f"<style>@page{{size:{width}px {height}px;margin:0}}</style>",
                encoding="utf8",
            )
            subprocess.run(
                [*common, "--no-pdf-header-footer", f"--print-to-pdf={Path(pdf_path).resolve()}", document.as_uri()],
                capture_output=True,
                timeout=90,
                check=True,
            )
    return {
        "renderer": detect_browser()[0],
        "width": width,
        "height": height,
        "scale": scale,
        "blocked_requests": None,
        "isolation": "CSP + host-resolver-rules + offline proxy",
    }


def _render_with_playwright_browser(
    browser,
    kind: str,
    path: Path,
    png_path,
    pdf_path,
    width: int,
    height: int | None,
    scale: int,
    inspect_dom: bool = False,
    allow_local_scripts: bool = False,
    wait_selector: str | None = None,
) -> dict:
    page = browser.new_page(
        viewport={"width": width, "height": height or 1},
        device_scale_factor=scale,
        offline=True,
        java_script_enabled=allow_local_scripts,
    )
    blocked: list[str] = []

    def route_request(route):
        url = route.request.url
        if _is_allowed_local_url(url):
            route.continue_()
        else:
            blocked.append(url)
            route.abort()

    page.route("**/*", route_request)
    try:
        page.goto(path.as_uri(), wait_until="load")
        if allow_local_scripts and wait_selector:
            page.wait_for_selector(wait_selector, timeout=15000)
        page.evaluate("document.fonts.ready")
        dimensions = page.evaluate(
            "({width: document.documentElement.scrollWidth, height: document.documentElement.scrollHeight})"
        )
        dom_audit = None
        if inspect_dom:
            dom_audit = page.evaluate(
                """() => {
                    const ids = Array.from(document.querySelectorAll('[id]')).map(e => e.id);
                    const uniqueIds = new Set(ids);
                    const svgs = document.querySelectorAll('svg').length;
                    const textEls = Array.from(document.querySelectorAll('h1,h2,h3,p,small,span,li,article'));
                    let clipped = 0;
                    for (const el of textEls) {
                        const style = getComputedStyle(el);
                        if ((style.overflow === 'hidden' || style.overflowX === 'hidden') && el.clientWidth > 0) {
                            if (el.scrollWidth > el.clientWidth + 2) clipped++;
                        }
                    }
                    return {
                        scrollWidth: document.documentElement.scrollWidth,
                        viewportWidth: window.innerWidth,
                        horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
                        svgCount: svgs,
                        idCount: ids.length,
                        duplicateIds: ids.length - uniqueIds.size,
                        clippedElements: clipped,
                    };
                }"""
            )
        if png_path:
            page.screenshot(path=str(png_path), full_page=height is None)
        if pdf_path:
            page.emulate_media(media="screen")
            page.pdf(
                path=str(pdf_path),
                width=f"{width}px",
                height=f"{height or dimensions['height']}px",
                print_background=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )
    finally:
        page.close()

    report = {
        "renderer": kind,
        "width": width,
        "height": height or dimensions["height"],
        "scale": scale,
        "blocked_requests": blocked,
    }
    if dom_audit is not None:
        report["dom_audit"] = dom_audit
    return report


class BrowserRenderer:
    """Reusable offline browser session for rendering multiple HTML documents efficiently."""

    def __init__(self):
        self._cm = None
        self._browser = None
        self.kind, self.executable = detect_browser()

    def __enter__(self):
        if self.executable and find_spec("playwright"):
            self._cm = browser_session()
            self._browser = self._cm.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._cm is not None:
            self._cm.__exit__(exc_type, exc, tb)
            self._cm = None
            self._browser = None

    def render(
        self,
        html_path,
        png_path=None,
        pdf_path=None,
        width: int = 1200,
        height: int | None = None,
        scale: int = 2,
        svg_fallback=None,
        inspect_dom: bool = False,
        allow_local_scripts: bool = False,
        wait_selector: str | None = None,
    ) -> dict:
        path = Path(html_path).resolve()
        if not path.is_file() or path.suffix.lower() not in (".html", ".htm"):
            raise ValueError("Expected an existing local HTML file")
        if scale not in (2, 3):
            raise ValueError("Scale must be 2 or 3")
        if not self.executable:
            return _handle_svg_fallback(path, png_path, pdf_path, svg_fallback)
        if self._browser is not None:
            return _render_with_playwright_browser(
                self._browser,
                self.kind,
                path,
                png_path,
                pdf_path,
                width,
                height,
                scale,
                inspect_dom=inspect_dom,
                allow_local_scripts=allow_local_scripts,
                wait_selector=wait_selector,
            )
        return _render_cli(path, self.executable, png_path, pdf_path, width, height, scale)

    def extract_dom_slide(
        self,
        html_path,
        *,
        width: int = 1920,
        height: int = 1080,
        scale: int = 2,
        allow_local_scripts: bool = False,
        wait_selector: str | None = None,
        rasterize_display_titles: bool = False,
    ) -> dict | None:
        """Extract Chromium DOM geometry + transparent visual slices strictly offline.

        Returns ``None`` cleanly when Playwright browser automation is unavailable
        so callers fall back gracefully to pure-stdlib geometry calculation.
        """
        if self._browser is None:
            return None
        from ..composer.dom_bridge import extract_slide_dom_geometry

        path = Path(html_path).resolve()
        if not path.is_file() or path.suffix.lower() not in (".html", ".htm"):
            raise ValueError("Expected an existing local HTML file")

        page = self._browser.new_page(
            viewport={"width": width, "height": height},
            device_scale_factor=scale,
            java_script_enabled=True,
        )
        blocked: list[str] = []

        def route_request(route):
            url = route.request.url
            if _is_allowed_local_url(url):
                route.continue_()
            else:
                blocked.append(url)
                route.abort()

        page.route("**/*", route_request)
        try:
            page.goto(path.as_uri(), wait_until="load")
            if allow_local_scripts and wait_selector:
                page.wait_for_selector(wait_selector, timeout=15000)
            dom_data = extract_slide_dom_geometry(
                page,
                rasterize_display_titles=rasterize_display_titles,
            )
            dom_data["blocked_requests"] = blocked
            return dom_data
        finally:
            page.close()


def _handle_svg_fallback(path: Path, png_path, pdf_path, svg_fallback) -> dict:
    if svg_fallback is None:
        raise RuntimeError("No local browser; provide a validated SVG fallback")
    from ..catalog import validate_svg_v2

    svg = Path(svg_fallback).read_text(encoding="utf8")
    validate_svg_v2(svg)
    target = Path(png_path or pdf_path or path.with_suffix(".svg")).with_suffix(".svg")
    target.write_text(svg, encoding="utf8")
    return {"renderer": "svg-fallback", "output": str(target)}


def render(
    html_path,
    png_path=None,
    pdf_path=None,
    width: int = 1200,
    height: int | None = None,
    scale: int = 2,
    svg_fallback=None,
    inspect_dom: bool = False,
    allow_local_scripts: bool = False,
    wait_selector: str | None = None,
) -> dict:
    """Render a local self-contained HTML file strictly offline into 2x/3x PNG and/or vector PDF."""
    with BrowserRenderer() as renderer:
        return renderer.render(
            html_path,
            png_path=png_path,
            pdf_path=pdf_path,
            width=width,
            height=height,
            scale=scale,
            svg_fallback=svg_fallback,
            inspect_dom=inspect_dom,
            allow_local_scripts=allow_local_scripts,
            wait_selector=wait_selector,
        )
