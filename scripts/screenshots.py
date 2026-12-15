"""Regenerate the README screenshots in docs/images/.

Builds each example story, opens it in the real AMP story player (the runtime
and web fonts load from the AMP and Google Fonts CDNs, so this needs network
access), screenshots chosen pages, and lays them out side by side as one strip
per example. The artwork comes from examples/assets/ (scripts/generate_assets.py).

    uv run --with playwright python scripts/screenshots.py
    uv run --with playwright python scripts/screenshots.py --all   # every page, for picking

Playwright needs a browser: it uses an installed Chrome, else
``uv run --with playwright playwright install chromium``. Images are written as
WebP when ``cwebp`` is installed (about a tenth of the size), else as PNG.
"""

from __future__ import annotations

import argparse
import base64
import functools
import re
import runpy
import shutil
import subprocess
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
OUT = ROOT / "docs" / "images"
WIDTH, HEIGHT = 360, 640  # CSS pixels; screenshots are taken at 2x

# example -> pages for its strip, in order
STRIPS = {
    "ca_backpacking": ["cover", "route-1", "stat", "chart"],
    "breaking_news": ["cover", "timeline-1", "fact-check", "takeaways"],
    "shopping_story": ["cover", "product-1", "deal-1", "framework"],
}
# README hero: one page from each theme family, plus a chart
HERO = [
    ("ca_backpacking", "cover"),
    ("breaking_news", "fact-check"),
    ("shopping_story", "deal-1"),
    ("ca_backpacking", "chart"),
]


def build_examples() -> dict[str, Path]:
    for name in STRIPS:
        runpy.run_path(str(EXAMPLES / f"{name}.py"), run_name="__main__")
    return {name: EXAMPLES / "output" / f"{name}.html" for name in STRIPS}


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass


def serve(root: Path) -> str:
    """Serve *root* over HTTP (AMP stories won't run from file:// URLs); return its URL."""
    handler = functools.partial(_QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


def shoot(browser, host: str, story: Path, page_id: str, dest: Path) -> Path:  # noqa: ANN001
    page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=2)
    page.goto(f"{host}{story.relative_to(EXAMPLES).as_posix()}#page={page_id}")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2500)  # entrance animations
    page.screenshot(path=str(dest))
    page.close()
    return dest


def strip(browser, shots: list[Path], dest: Path) -> None:  # noqa: ANN001
    """Lay screenshots out in a row with rounded corners, as one PNG."""
    imgs = "".join(
        f'<img src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}">'
        for p in shots
    )
    html = (
        "<style>body{margin:0}#s{display:inline-flex;gap:24px;padding:24px;background:transparent}"
        f"img{{width:{WIDTH}px;height:{HEIGHT}px;border-radius:18px;"
        "box-shadow:0 6px 24px rgba(0,0,0,.18)}</style>"
        f'<div id="s">{imgs}</div>'
    )
    page = browser.new_page(device_scale_factor=1.5)
    page.set_content(html)
    png = dest.with_suffix(".png")
    page.locator("#s").screenshot(path=str(png), omit_background=True)
    page.close()
    if shutil.which("cwebp"):
        webp = dest.with_suffix(".webp")
        subprocess.run(["cwebp", "-quiet", "-q", "82", str(png), "-o", str(webp)], check=True)
        png.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="screenshot every page into a tmp dir")
    args = parser.parse_args()
    stories = build_examples()
    host = serve(EXAMPLES)  # the stories load their art from ../assets/
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except Error:
            browser = p.chromium.launch()
        with tempfile.TemporaryDirectory() as tmp:
            shots_dir = Path(tmp)
            if args.all:
                for name, story in stories.items():
                    for page_id in re.findall(r'<amp-story-page id="([^"]+)"', story.read_text()):
                        dest = OUT / "all" / f"{name}-{page_id}.png"
                        dest.parent.mkdir(exist_ok=True)
                        shoot(browser, host, story, page_id, dest)
                print(f"Wrote every page to {OUT / 'all'}")
                return
            for name, ids in STRIPS.items():
                shots = [
                    shoot(browser, host, stories[name], i, shots_dir / f"{name}-{i}.png")
                    for i in ids
                ]
                strip(browser, shots, OUT / f"{name}.png")
            hero = [
                shoot(browser, host, stories[name], i, shots_dir / f"hero-{name}-{i}.png")
                for name, i in HERO
            ]
            strip(browser, hero, OUT / "hero.png")
        browser.close()
    print(f"Wrote {len(STRIPS) + 1} images to {OUT}")
    for f in sorted(OUT.iterdir()):
        print(f"  {f.name}  {f.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
