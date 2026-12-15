# ruff: noqa: E501 -- inline SVG markup reads better unwrapped
"""Generate the artwork the example stories use, into examples/assets/.

Everything is drawn from code with fixed random seeds: no photos, logos, fonts
or video from anywhere else, so the examples are free to copy and work offline.

- Scenes are SVG (small, sharp at any size, and readable diffs).
- Logos (PNG), posters (JPEG) and the looping hero videos (MP4) are rasterised
  from the same drawings with Playwright; the videos are then encoded with
  ffmpeg.

    uv run --with playwright python scripts/generate_assets.py

Playwright uses an installed Chrome, else
``uv run --with playwright playwright install chromium``.
"""

from __future__ import annotations

import math
import random
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Error, Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "examples" / "assets"
W, H = 720, 1280  # portrait scenes; every scene also draws at other sizes
VIDEO_W, VIDEO_H, FPS, SECONDS = 540, 960, 24, 6

Scene = Callable[..., str]

# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------


def n(x: float) -> str:
    return f"{x:.1f}".removesuffix(".0")


def svg(
    w: float, h: float, body: str, defs: str = "", *, size: tuple[int, int] | None = None
) -> str:
    out_w, out_h = size or (int(w), int(h))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(w)} {n(h)}" '
        f'width="{out_w}" height="{out_h}" preserveAspectRatio="xMidYMid slice">'
        f"<defs>{defs}</defs>{body}</svg>\n"
    )


def _stops(stops: list[tuple]) -> str:
    out = []
    for offset, color, *alpha in stops:
        op = f' stop-opacity="{alpha[0]}"' if alpha else ""
        out.append(f'<stop offset="{offset}" stop-color="{color}"{op}/>')
    return "".join(out)


def linear(id_: str, stops: list[tuple], x2: float = 0, y2: float = 1) -> str:
    return f'<linearGradient id="{id_}" x1="0" y1="0" x2="{x2}" y2="{y2}">{_stops(stops)}</linearGradient>'


def radial(id_: str, stops: list[tuple], cx: float = 0.5, cy: float = 0.5, r: float = 0.5) -> str:
    return (
        f'<radialGradient id="{id_}" cx="{cx}" cy="{cy}" r="{r}">{_stops(stops)}</radialGradient>'
    )


def blur(id_: str, sd: float) -> str:
    return (
        f'<filter id="{id_}" x="-50%" y="-50%" width="200%" height="200%">'
        f'<feGaussianBlur stdDeviation="{sd}"/></filter>'
    )


def rect(x: float, y: float, w: float, h: float, fill: str, extra: str = "") -> str:
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}"{extra}/>'


def mix(a: str, b: str, t: float) -> str:
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb, strict=True))


def ridge(
    rng: random.Random,
    x0: float,
    x1: float,
    y: float,
    amp: float,
    rough: float = 0.52,
    depth: int = 7,
) -> list[tuple[float, float]]:
    """A mountain skyline by midpoint displacement."""
    ys = [y + rng.uniform(-amp, amp) * 0.5, y + rng.uniform(-amp, amp) * 0.5]
    a = amp
    for _ in range(depth):
        new: list[float] = []
        for i in range(len(ys) - 1):
            new += [ys[i], (ys[i] + ys[i + 1]) / 2 + rng.uniform(-a, a)]
        new.append(ys[-1])
        ys, a = new, a * rough
    step = (x1 - x0) / (len(ys) - 1)
    return [(x0 + i * step, v) for i, v in enumerate(ys)]


def shaped_ridge(
    rng: random.Random, w: float, h: float, ctrl: list[tuple[float, float]], amp: float
) -> list[tuple[float, float]]:
    """A ridge that follows the (x, y) fractions in *ctrl*, roughened with noise."""
    noise = ridge(rng, -0.05 * w, 1.05 * w, 0, amp, depth=7)
    pts = []
    for x, dy in noise:
        fx = x / w
        for (ax, ay), (bx, by) in zip(ctrl, ctrl[1:], strict=False):
            if ax <= fx <= bx:
                y = ay + (by - ay) * (fx - ax) / (bx - ax)
                break
        else:
            y = ctrl[0][1] if fx < ctrl[0][0] else ctrl[-1][1]
        pts.append((x, y * h + dy))
    return pts


def area(points: list[tuple[float, float]], bottom: float, fill: str, extra: str = "") -> str:
    d = f"M{n(points[0][0])},{n(bottom)} " + " ".join(f"L{n(x)},{n(y)}" for x, y in points)
    return f'<path d="{d} L{n(points[-1][0])},{n(bottom)}Z" fill="{fill}"{extra}/>'


def pine(x: float, base: float, h: float) -> str:
    """Path data for one pine tree silhouette."""
    w = h * 0.4
    d = []
    for i in range(4):
        top = base - h + i * h * 0.2
        bot = base - h + (i + 1) * h * 0.22 + h * 0.08
        half = w * (0.35 + 0.65 * (i + 1) / 4) / 2
        d.append(f"M{n(x)},{n(top)}L{n(x + half)},{n(bot)}L{n(x - half)},{n(bot)}Z")
    t = h * 0.03
    d.append(f"M{n(x - t)},{n(base - h * 0.1)}h{n(2 * t)}V{n(base)}h{n(-2 * t)}Z")
    return "".join(d)


def stars(
    rng: random.Random,
    count: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    rmax: float = 1.6,
    t: float | None = None,
) -> str:
    out = []
    for _ in range(count):
        x, y = rng.uniform(x0, x1), y0 + (y1 - y0) * rng.random() ** 1.7
        r, op, phase = rng.uniform(0.4, rmax), rng.uniform(0.25, 0.9), rng.random()
        if t is not None:  # twinkle, periodic so videos loop
            op *= 0.65 + 0.35 * math.sin(2 * math.pi * (t + phase))
        out.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="#fff" opacity="{op:.2f}"/>')
    return "".join(out)


def sway(t: float | None, amount: float) -> str:
    """A translate that swings and returns, so video loops are seamless."""
    if t is None:
        return ""
    return f' transform="translate({n(amount * math.sin(2 * math.pi * t))},0)"'


def smooth(points: list[tuple[float, float]]) -> str:
    """Catmull-Rom through *points*, as SVG cubic Beziers."""
    d = f"M{n(points[0][0])},{n(points[0][1])}"
    for i in range(len(points) - 1):
        p0 = points[max(i - 1, 0)]
        p1, p2 = points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{n(c1[0])},{n(c1[1])} {n(c2[0])},{n(c2[1])} {n(p2[0])},{n(p2[1])}"
    return d


# ---------------------------------------------------------------------------
# Trail Atlas (ca_backpacking, SUMMIT_THEME)
# ---------------------------------------------------------------------------


def summit_dawn(
    w: float = W, h: float = H, t: float | None = None, size: tuple[int, int] | None = None
) -> str:
    rng = random.Random(11)
    defs = (
        linear("sky", [(0, "#0b2130"), (0.34, "#26434b"), (0.5, "#b9744a"), (0.6, "#f2b66e")])
        + radial("sun", [(0, "#fff4d6"), (0.2, "#ffd88a", 0.85), (1, "#ffb050", 0)])
        + linear("lake", [(0, "#d39158"), (0.12, "#4a5652"), (1, "#0f1b1e")])
        + linear("haze", [(0, "#f2b66e", 0), (1, "#f2b66e", 0.4)])
    )
    sx, sy = 0.64 * w, 0.5 * h
    body = [rect(0, 0, w, h, "url(#sky)"), stars(rng, 80, 0, 0, w, 0.38 * h, t=t)]
    body.append(f'<circle cx="{n(sx)}" cy="{n(sy)}" r="{n(0.32 * w)}" fill="url(#sun)"/>')
    body.append(f'<circle cx="{n(sx)}" cy="{n(sy)}" r="{n(0.05 * w + 6)}" fill="#fff1cf"/>')
    layers = [
        (0.52, 0.15, "#8d8a7c", 4),
        (0.58, 0.11, "#62706a", 8),
        (0.645, 0.08, "#3e5554", 14),
        (0.7, 0.06, "#26393b", 22),
    ]
    for i, (base, amp, color, k) in enumerate(layers):
        pts = ridge(rng, -0.08 * w, 1.08 * w, base * h, amp * h, rough=0.56)
        body.append(area(pts, h, color, sway(t, k)))
        if i == 1:
            body.append(rect(0, 0.44 * h, w, 0.3 * h, "url(#haze)"))
    body.append(rect(0, 0.74 * h, w, 0.26 * h, "url(#lake)"))
    for i in range(16):  # the sun's reflection
        y = 0.745 * h + i * 0.011 * h * (1 + i * 0.16)
        rw = 0.13 * w * (1 - i / 19) * rng.uniform(0.55, 1.1)
        body.append(
            rect(
                sx - rw / 2, y, rw, 2.6, "#ffd38a", f' opacity="{0.75 * (1 - i / 16):.2f}" rx="1.3"'
            )
        )
    for _ in range(26):
        x, y = rng.uniform(0, w), rng.uniform(0.75 * h, 0.9 * h)
        body.append(rect(x, y, rng.uniform(20, 90), 1.2, "#fff", ' opacity="0.07"'))
    shore = ridge(rng, -0.08 * w, 1.08 * w, 0.87 * h, 0.02 * h, depth=5)
    trees = "".join(
        pine(x, 0.885 * h + rng.uniform(-8, 8), rng.uniform(0.17, 0.3) * h)
        for x in [rng.uniform(-0.04, 0.22) * w for _ in range(7)]
        + [rng.uniform(0.8, 1.04) * w for _ in range(6)]
    )
    body.append(
        f'<g{sway(t, 32)}>{area(shore, h, "#0d181b")}<path d="{trees}" fill="#0b1517"/></g>'
    )
    return svg(w, h, "".join(body), defs, size=size)


def summit_forest(w: float = W, h: float = H) -> str:
    rng = random.Random(12)
    defs = (
        linear("sky", [(0, "#e1e2cf"), (0.35, "#aebcad"), (1, "#2f4746")])
        + linear("fog", [(0, "#eef0e2", 0), (0.5, "#eef0e2", 0.5), (1, "#eef0e2", 0)])
        + blur("soft", 14)
    )
    body = [rect(0, 0, w, h, "url(#sky)")]
    rays = "".join(
        f'<path d="M{n(0.12 * w)},{n(-0.05 * h)} L{n((0.1 + a) * w)},{n(h)} L{n((0.18 + a) * w)},{n(h)}Z"/>'
        for a in (0.05, 0.28, 0.5, 0.75)
    )
    body.append(f'<g fill="#fffbe8" opacity="0.12" filter="url(#soft)">{rays}</g>')
    rows = 6
    for r in range(rows):
        depth = r / (rows - 1)
        color = mix("#b2c1b4", "#0f1d1f", depth**0.8)
        base, th = h * (0.42 + 0.1 * r), h * (0.11 + 0.095 * r)
        step = 34 + 34 * r
        x, d = -20.0, []
        while x < w + 20:
            if r < 4 or not (0.22 * w < x < 0.78 * w):
                d.append(
                    pine(x, base + rng.uniform(-0.015, 0.015) * h, th * rng.uniform(0.75, 1.15))
                )
            x += step * rng.uniform(0.6, 1.2)
        if r == 4:
            body.append(rect(0, base - 0.02 * h, w, h, mix("#b2c1b4", "#0f1d1f", 0.7)))
        body.append(f'<path d="{"".join(d)}" fill="{color}"/>')
        if r < 3:
            body.append(rect(0, base - 0.07 * h, w, 0.12 * h, "url(#fog)"))
    return svg(w, h, "".join(body), defs)


def summit_granite(w: float = W, h: float = H) -> str:
    rng = random.Random(13)
    dome = (
        f"M{n(0.34 * w)},{n(0.7 * h)} C{n(0.4 * w)},{n(0.42 * h)} {n(0.55 * w)},{n(0.3 * h)} {n(0.71 * w)},{n(0.3 * h)} "
        f"C{n(0.88 * w)},{n(0.3 * h)} {n(1.02 * w)},{n(0.42 * h)} {n(1.08 * w)},{n(0.7 * h)}Z"
    )
    wall = ridge(rng, -0.04 * w, 0.4 * w, 0.24 * h, 0.05 * h, depth=5)
    wall_d = (
        f"M{n(-0.04 * w)},{n(0.72 * h)} "
        + " ".join(f"L{n(x)},{n(y)}" for x, y in wall)
        + f" L{n(0.42 * w)},{n(0.72 * h)}Z"
    )
    fall_x = 0.24 * w
    fall_top = min(y for x, y in wall if abs(x - fall_x) < 12) + 6
    defs = (
        linear("sky", [(0, "#5a8ca6"), (0.5, "#b7cccf"), (0.72, "#f0d9b2")])
        + linear("granite", [(0, "#f1e6d0"), (0.55, "#cbbda4"), (1, "#7b7264")], x2=1, y2=0)
        + linear("wall", [(0, "#e6dac2"), (0.7, "#a89b85"), (1, "#6e665a")], x2=1, y2=0)
        + linear("fall", [(0, "#ffffff", 0.95), (1, "#ffffff", 0.6)])
        + f'<clipPath id="dome"><path d="{dome}"/></clipPath><clipPath id="wallc"><path d="{wall_d}"/></clipPath>'
        + blur("mist", 12)
    )
    body = [rect(0, 0, w, h, "url(#sky)")]
    body.append(area(ridge(rng, -40, w + 40, 0.5 * h, 0.05 * h), h, "#9fb1b1", ' opacity="0.8"'))

    def streaks(x0: float, x1: float, y0: float) -> str:
        out = []
        for _ in range(22):
            x = rng.uniform(x0, x1) * w
            out.append(
                f'<path d="M{n(x)},{n(y0 * h)} Q{n(x + rng.uniform(-14, 14))},{n(0.45 * h)} {n(x + rng.uniform(-8, 8))},{n(0.72 * h)}" '
                f'stroke="#5f584d" stroke-width="{n(rng.uniform(1, 3.5))}" opacity="{rng.uniform(0.1, 0.25):.2f}" fill="none"/>'
            )
        return "".join(out)

    body.append(f'<path d="{dome}" fill="url(#granite)"/>')
    body.append(
        f'<g clip-path="url(#dome)">{streaks(0.38, 1.0, 0.28)}{rect(0.86 * w, 0, 0.3 * w, h, "#4f4941", ' opacity="0.45"')}</g>'
    )
    body.append(f'<path d="{wall_d}" fill="url(#wall)"/>')
    body.append(
        f'<g clip-path="url(#wallc)">{streaks(0.0, 0.4, 0.18)}{rect(0.33 * w, 0, 0.1 * w, h, "#4f4941", ' opacity="0.4"')}</g>'
    )
    body.append(
        f'<path d="M{n(fall_x - 5)},{n(fall_top)} C{n(fall_x - 6)},{n(0.45 * h)} {n(fall_x - 12)},{n(0.6 * h)} {n(fall_x - 16)},{n(0.69 * h)} '
        f'H{n(fall_x + 16)} C{n(fall_x + 10)},{n(0.6 * h)} {n(fall_x + 6)},{n(0.45 * h)} {n(fall_x + 5)},{n(fall_top)}Z" fill="url(#fall)"/>'
    )
    body.append(
        f'<ellipse cx="{n(fall_x)}" cy="{n(0.69 * h)}" rx="{n(0.11 * w)}" ry="{n(0.03 * h)}" fill="#fff" opacity="0.6" filter="url(#mist)"/>'
    )
    body.append(area(ridge(rng, -40, w + 40, 0.69 * h, 0.02 * h, depth=5), h, "#33503f"))
    for r, color in enumerate(("#25402f", "#183024", "#0f2019")):
        base, th = h * (0.74 + 0.08 * r), h * (0.07 + 0.06 * r)
        d, x = [], -10.0
        while x < w + 10:
            d.append(pine(x, base + rng.uniform(-6, 6), th * rng.uniform(0.7, 1.2)))
            x += (18 + 16 * r) * rng.uniform(0.6, 1.2)
        body.append(f'<path d="{"".join(d)}" fill="{color}"/>')
    body.append(rect(0, 0.89 * h, w, 0.11 * h, "#0f2019"))
    return svg(w, h, "".join(body), defs)


def summit_camp(w: float = W, h: float = H) -> str:
    rng = random.Random(14)
    defs = (
        linear("sky", [(0, "#050b12"), (0.55, "#0f2333"), (0.78, "#1f3e4b")])
        + radial("band", [(0, "#d3deea", 0.32), (1, "#d3deea", 0)])
        + radial("glow", [(0, "#ffb35c", 0.55), (1, "#ffb35c", 0)])
        + linear("tent", [(0, "#ffdb93"), (1, "#e0843a")])
        + blur("b18", 18)
        + blur("b4", 4)
    )
    cx, cy, ang = w / 2, 0.34 * h, math.radians(-35)
    body = [rect(0, 0, w, h, "url(#sky)")]
    body.append(
        f'<ellipse cx="{n(cx)}" cy="{n(cy)}" rx="{n(0.95 * h)}" ry="{n(0.075 * h)}" fill="url(#band)" '
        f'filter="url(#b18)" transform="rotate(-35 {n(cx)} {n(cy)})"/>'
    )
    dots = []
    for _ in range(320):
        s, o = rng.uniform(-0.8, 0.8) * h, rng.gauss(0, 0.04 * h)
        x, y = (
            cx + s * math.cos(ang) - o * math.sin(ang),
            cy + s * math.sin(ang) + o * math.cos(ang),
        )
        if 0 <= x <= w and 0 <= y <= 0.75 * h:
            dots.append(
                f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(rng.uniform(0.3, 1.3))}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>'
            )
    body.append(f'<g fill="#fff">{"".join(dots)}</g>')
    body.append(stars(rng, 140, 0, 0, w, 0.72 * h))
    for _ in range(12):
        x, y = rng.uniform(0, w), rng.uniform(0, 0.6 * h)
        body.append(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="5" fill="#cfe0ff" opacity="0.35" filter="url(#b4)"/><circle cx="{n(x)}" cy="{n(y)}" r="1.8" fill="#fff"/>'
        )
    body.append(area(ridge(rng, -40, w + 40, 0.66 * h, 0.05 * h), h, "#12222b"))
    body.append(area(ridge(rng, -40, w + 40, 0.75 * h, 0.03 * h, depth=6), h, "#0a141a"))
    tx, ty = 0.47 * w, 0.82 * h
    tw, th = 0.11 * w, 0.1 * h
    body.append(f'<circle cx="{n(tx)}" cy="{n(ty - th / 2)}" r="{n(0.26 * w)}" fill="url(#glow)"/>')
    body.append(
        f'<ellipse cx="{n(tx)}" cy="{n(ty + 4)}" rx="{n(0.2 * w)}" ry="{n(0.016 * h)}" fill="#ffb35c" opacity="0.28" filter="url(#b4)"/>'
    )
    body.append(
        f'<path d="M{n(tx - tw)},{n(ty)} L{n(tx)},{n(ty - th)} L{n(tx + tw)},{n(ty)}Z" fill="url(#tent)"/>'
    )
    body.append(
        f'<path d="M{n(tx - tw * 0.28)},{n(ty)} L{n(tx)},{n(ty - th * 0.72)} L{n(tx + tw * 0.28)},{n(ty)}Z" fill="#7a3d16"/>'
    )
    fx, fy = 0.68 * w, 0.835 * h
    body.append(f'<circle cx="{n(fx)}" cy="{n(fy - 10)}" r="{n(0.08 * w)}" fill="url(#glow)"/>')
    body.append(
        f'<path d="M{n(fx - 16)},{n(fy)} L{n(fx + 16)},{n(fy - 6)} M{n(fx - 16)},{n(fy - 6)} L{n(fx + 16)},{n(fy)}" stroke="#3a2416" stroke-width="5" stroke-linecap="round"/>'
    )
    for dx, fh, color in ((-6, 30, "#ff7a2f"), (5, 24, "#ff9f3d"), (0, 16, "#ffe08a")):
        x = fx + dx
        body.append(
            f'<path d="M{n(x)},{n(fy - 4 - fh)} C{n(x + 9)},{n(fy - 14)} {n(x + 8)},{n(fy - 3)} {n(x)},{n(fy - 3)} C{n(x - 8)},{n(fy - 3)} {n(x - 9)},{n(fy - 14)} {n(x)},{n(fy - 4 - fh)}Z" fill="{color}"/>'
        )
    trees = "".join(
        pine(x, 0.87 * h, rng.uniform(0.2, 0.34) * h)
        for x in [rng.uniform(-0.05, 0.2) * w for _ in range(5)]
        + [rng.uniform(0.84, 1.05) * w for _ in range(4)]
    )
    body.append(f'<path d="{trees}" fill="#05090c"/>{rect(0, 0.86 * h, w, 0.14 * h, "#05090c")}')
    return svg(w, h, "".join(body), defs)


def summit_twilight(w: float = W, h: float = H) -> str:
    rng = random.Random(15)
    colors = ("#3b5470", "#273d55", "#16263a")
    defs = (
        linear("sky", [(0, "#081426"), (0.4, "#1f3a5f"), (0.62, "#7e9aba")])
        + "".join(
            linear(f"snow{i}", [(0, "#eef3f8"), (0.07, "#c6d4e2"), (0.2, c)])
            for i, c in enumerate(colors)
        )
        + f'<mask id="crescent"><circle cx="{n(0.72 * w)}" cy="{n(0.15 * h)}" r="34" fill="#fff"/>'
        f'<circle cx="{n(0.72 * w + 14)}" cy="{n(0.15 * h - 8)}" r="30" fill="#000"/></mask>'
        + blur("b10", 10)
    )
    body = [rect(0, 0, w, h, "url(#sky)"), stars(rng, 90, 0, 0, w, 0.4 * h)]
    body.append(
        f'<circle cx="{n(0.72 * w)}" cy="{n(0.15 * h)}" r="46" fill="#dfe8f5" opacity="0.25" filter="url(#b10)"/>'
    )
    body.append(f'<rect width="{n(w)}" height="{n(h)}" fill="#f4efe6" mask="url(#crescent)"/>')
    shapes = [
        [(0, 0.46), (0.18, 0.3), (0.3, 0.4), (0.48, 0.24), (0.62, 0.38), (0.8, 0.29), (1, 0.42)],
        [(0, 0.56), (0.2, 0.45), (0.42, 0.57), (0.66, 0.44), (0.85, 0.53), (1, 0.48)],
        [(0, 0.67), (0.3, 0.61), (0.55, 0.68), (0.8, 0.61), (1, 0.65)],
    ]
    for i, (ctrl, amp) in enumerate(zip(shapes, (0.03, 0.022, 0.014), strict=True)):
        body.append(area(shaped_ridge(rng, w, h, ctrl, amp * h), h, f"url(#snow{i})"))
    body.append(rect(0, 0.8 * h, w, 0.2 * h, "#0d1928"))
    for _ in range(40):
        x, y, s = rng.uniform(0, w), rng.uniform(0.8 * h, h), rng.uniform(1.5, 3.5)
        body.append(
            f'<path d="M{n(x)},{n(y - s)} L{n(x + s / 3)},{n(y)} L{n(x)},{n(y + s)} L{n(x - s / 3)},{n(y)}Z" fill="#dfeaff" opacity="{rng.uniform(0.3, 0.7):.2f}"/>'
        )
    return svg(w, h, "".join(body), defs)


def summit_topo(w: float = W, h: float = H) -> str:
    rng = random.Random(16)
    defs = radial("vig", [(0, "#1d3133"), (1, "#0f1a1c")], r=0.75)
    body = [rect(0, 0, w, h, "url(#vig)")]
    grid = "".join(f"M{x},0V{h}" for x in range(0, int(w) + 1, 120)) + "".join(
        f"M0,{y}H{w}" for y in range(0, int(h) + 1, 120)
    )
    body.append(f'<path d="{grid}" stroke="#223a3b" stroke-width="1"/>')
    hills = [((0.27, 0.24), 13), ((0.72, 0.43), 15), ((0.33, 0.72), 12), ((0.86, 0.85), 8)]
    for (fx, fy), rings in hills:
        cx, cy = fx * w, fy * h
        harmonics = [(k, rng.uniform(0.04, 0.12), rng.uniform(0, 6.28)) for k in (2, 3, 5)]
        for ring in range(1, rings + 1):
            r = ring * 13.5
            pts = []
            for j in range(97):
                a = j / 96 * 2 * math.pi
                rr = r * (1 + sum(amp * math.sin(k * a + ph) for k, amp, ph in harmonics))
                pts.append(f"{n(cx + rr * math.cos(a))},{n(cy + rr * math.sin(a) * 1.1)}")
            index = ring % 5 == 0
            body.append(
                f'<polygon points="{" ".join(pts)}" fill="none" stroke="{"#7d9a8f" if index else "#45625e"}" '
                f'stroke-width="{2 if index else 1.2}" opacity="{0.85 if index else 0.6}"/>'
            )
    route = [
        (0.1, 0.97),
        (0.16, 0.86),
        (0.12, 0.76),
        (0.2, 0.62),
        (0.44, 0.56),
        (0.52, 0.5),
        (0.6, 0.47),
        (0.7, 0.44),
    ]
    pts = [(x * w, y * h) for x, y in route]
    d = smooth(pts)
    body.append(
        f'<path d="{d}" fill="none" stroke="#0a1414" stroke-width="11" stroke-linecap="round" opacity="0.7"/>'
    )
    body.append(
        f'<path d="{d}" fill="none" stroke="#d7a14d" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="1 11"/>'
    )
    sx, sy = pts[1]
    body.append(
        f'<circle cx="{n(sx)}" cy="{n(sy)}" r="10" fill="#d7a14d" stroke="#0a1414" stroke-width="4"/>'
    )
    cx, cy = pts[4]
    body.append(
        f'<circle cx="{n(cx)}" cy="{n(cy)}" r="17" fill="#f4efe6" stroke="#0a1414" stroke-width="4"/>'
    )
    body.append(
        f'<path d="M{n(cx - 9)},{n(cy + 6)} L{n(cx)},{n(cy - 8)} L{n(cx + 9)},{n(cy + 6)}Z" fill="#152226"/>'
    )
    ex, ey = pts[-1]
    body.append(
        f'<path d="M{n(ex)},{n(ey)} V{n(ey - 46)}" stroke="#f4efe6" stroke-width="4" stroke-linecap="round"/>'
    )
    body.append(
        f'<path d="M{n(ex + 2)},{n(ey - 46)} L{n(ex + 34)},{n(ey - 36)} L{n(ex + 2)},{n(ey - 26)}Z" fill="#d7a14d"/>'
    )
    return svg(w, h, "".join(body), defs)


def summit_alpenglow(w: float = W, h: float = H) -> str:
    rng = random.Random(17)
    defs = (
        linear("sky", [(0, "#1d1a2e"), (0.38, "#5a2f45"), (0.6, "#c8604a"), (0.72, "#f1a45e")])
        + linear("lit", [(0, "#f0a27a"), (0.3, "#a3504f"), (1, "#2a1c26")])
        + radial("sun", [(0, "#ffd9a0", 0.8), (1, "#ffd9a0", 0)])
    )
    body = [rect(0, 0, w, h, "url(#sky)"), stars(rng, 40, 0, 0, w, 0.3 * h)]
    body.append(
        f'<circle cx="{n(0.25 * w)}" cy="{n(0.62 * h)}" r="{n(0.45 * w)}" fill="url(#sun)"/>'
    )
    peak = shaped_ridge(
        rng,
        w,
        h,
        [(0, 0.66), (0.22, 0.5), (0.36, 0.54), (0.56, 0.25), (0.7, 0.45), (0.82, 0.4), (1, 0.62)],
        0.035 * h,
    )
    body.append(area(peak, h, "url(#lit)"))
    body.append(
        f'<path d="M{n(0.565 * w)},{n(0.26 * h)} L{n(0.6 * w)},{n(0.5 * h)} L{n(0.52 * w)},{n(0.8 * h)} L{n(1.05 * w)},{n(0.8 * h)} '
        f'L{n(1.05 * w)},{n(0.62 * h)} L{n(0.82 * w)},{n(0.41 * h)} L{n(0.7 * w)},{n(0.46 * h)}Z" fill="#1a1220" opacity="0.4"/>'
    )
    body.append(area(ridge(rng, -40, w + 40, 0.74 * h, 0.035 * h), h, "#22161f"))
    body.append(area(ridge(rng, -40, w + 40, 0.84 * h, 0.02 * h, depth=6), h, "#120c13"))
    return svg(w, h, "".join(body), defs)


def logo_trail_atlas() -> str:
    return svg(
        192,
        192,
        '<rect width="192" height="192" rx="44" fill="#152226"/>'
        '<circle cx="136" cy="62" r="15" fill="#f4efe6"/>'
        '<path d="M86,150 L124,82 L164,150Z" fill="#d7a14d"/>'
        '<path d="M28,150 L80,64 L132,150Z" fill="#f4efe6"/>'
        '<path d="M64,90 L80,64 L96,90 L88,84 L80,94 L72,84Z" fill="#152226" opacity="0.25"/>',
    )


# ---------------------------------------------------------------------------
# Signal Desk (breaking_news, SIGNAL_THEME)
# ---------------------------------------------------------------------------


class Windows:
    """Collects lit windows into one path per colour, to keep files small."""

    def __init__(self) -> None:
        self.groups: dict[tuple[str, float], list[str]] = {}

    def add(self, x: float, y: float, w: float, h: float, color: str, op: float) -> None:
        key = (color, round(op * 4) / 4)
        self.groups.setdefault(key, []).append(f"M{n(x)},{n(y)}h{n(w)}v{n(h)}h{n(-w)}z")

    def render(self) -> str:
        return "".join(
            f'<path d="{"".join(d)}" fill="{c}" opacity="{op}"/>'
            for (c, op), d in sorted(self.groups.items())
        )


def skyline(
    rng: random.Random,
    w: float,
    h: float,
    rows: list[tuple[float, float, float, str, float]],
    lit: Callable[[float, int], float],
    windows: Windows,
    beacons: list[tuple[float, float]] | None = None,
) -> str:
    """Rows of buildings: (base, min height, max height, colour, window scale)."""
    out = []
    for r, (base, lo, hi, color, scale) in enumerate(rows):
        x = -rng.uniform(0, 40)
        while x < w:
            bw = rng.uniform(34, 86) * (0.8 + 0.3 * r)
            bh = rng.uniform(lo, hi) * h
            top = base * h - bh
            parts = [f"M{n(x)},{n(base * h + 40)}V{n(top)}h{n(bw)}V{n(base * h + 40)}z"]
            if rng.random() < 0.3:
                parts.append(
                    f"M{n(x + bw * 0.2)},{n(top)}v{n(-bh * 0.06)}h{n(bw * 0.6)}v{n(bh * 0.06)}z"
                )
            if rng.random() < 0.18:
                parts.append(f"M{n(x + bw / 2 - 1.5)},{n(top)}v{n(-bh * 0.14)}h3v{n(bh * 0.14)}z")
                if beacons is not None:
                    beacons.append((x + bw / 2, top - bh * 0.14))
            out.append(f'<path d="{"".join(parts)}" fill="{color}"/>')
            ww, wh, gx, gy = 3.5 * scale, 5 * scale, 8 * scale, 11 * scale
            p = lit(x + bw / 2, r)
            cols = int((bw - 8) // gx)
            for row in range(int((bh - 10) // gy)):
                for col in range(cols):
                    if rng.random() < p:
                        color_w = "#ffd27a" if rng.random() < 0.75 else "#cfe3ff"
                        windows.add(
                            x + 6 + col * gx,
                            top + 8 + row * gy,
                            ww,
                            wh,
                            color_w,
                            rng.uniform(0.45, 1),
                        )
            x += bw + rng.uniform(-4, 10)
    return "".join(out)


def signal_city(w: float = W, h: float = H) -> str:
    rng = random.Random(21)
    defs = (
        linear("sky", [(0, "#050a13"), (0.5, "#0b1525"), (0.78, "#1c2537"), (1, "#2b2532")])
        + blur("b30", 30)
        + blur("b3", 3)
    )
    body = [rect(0, 0, w, h, "url(#sky)"), stars(rng, 50, 0, 0, w, 0.4 * h, rmax=1.2)]
    body.append(
        f'<ellipse cx="{n(0.18 * w)}" cy="{n(0.8 * h)}" rx="{n(0.5 * w)}" ry="{n(0.16 * h)}" fill="#ff9a62" opacity="0.22" filter="url(#b30)"/>'
    )
    body.append(
        f'<ellipse cx="{n(0.9 * w)}" cy="{n(0.8 * h)}" rx="{n(0.4 * w)}" ry="{n(0.16 * h)}" fill="#ff9a62" opacity="0.18" filter="url(#b30)"/>'
    )
    dark = (0.36 * w, 0.68 * w)
    windows, beacons = Windows(), []
    rows = [
        (0.78, 0.14, 0.36, "#1a2436", 1.2),
        (0.86, 0.16, 0.46, "#111a2a", 1.5),
        (0.94, 0.1, 0.28, "#0a111d", 1.8),
    ]
    body.append(
        skyline(
            rng,
            w,
            h,
            rows,
            lambda x, r: 0.015 if dark[0] < x < dark[1] and r else 0.42,
            windows,
            beacons,
        )
    )
    body.append(windows.render())
    for x, y in beacons:
        if dark[0] < x < dark[1]:
            body.append(
                f'<circle cx="{n(x)}" cy="{n(y)}" r="7" fill="#ff5a5f" opacity="0.5" filter="url(#b3)"/><circle cx="{n(x)}" cy="{n(y)}" r="2.4" fill="#ff5a5f"/>'
            )
    body.append(rect(0, 0.93 * h, w, 0.07 * h, "#080e18"))
    return svg(w, h, "".join(body), defs)


def signal_dawn(
    w: float = W, h: float = H, t: float | None = None, size: tuple[int, int] | None = None
) -> str:
    rng = random.Random(22)
    defs = (
        linear("sky", [(0, "#192646"), (0.42, "#6a4868"), (0.64, "#df7f5e"), (0.76, "#f6b77a")])
        + radial("sun", [(0, "#fff0c8"), (0.15, "#ffd590", 0.8), (1, "#ffb070", 0)])
        + blur("b16", 16)
    )
    body = [rect(0, 0, w, h, "url(#sky)")]
    body.append(
        f'<circle cx="{n(0.62 * w)}" cy="{n(0.74 * h)}" r="{n(0.5 * w)}" fill="url(#sun)"/>'
    )
    for i in range(5):
        y, cw = rng.uniform(0.12, 0.5) * h, rng.uniform(0.4, 0.8) * w
        x = rng.uniform(-0.2, 0.8) * w
        body.append(
            f'<g{sway(t, 18 + 6 * i)}><ellipse cx="{n(x)}" cy="{n(y)}" rx="{n(cw / 2)}" ry="{n(rng.uniform(10, 22))}" '
            f'fill="#ffd2b0" opacity="{rng.uniform(0.15, 0.3):.2f}" filter="url(#b16)"/></g>'
        )
    windows = Windows()
    rows = [
        (0.78, 0.1, 0.22, "#4a3654", 0.8),
        (0.84, 0.12, 0.3, "#2c2038", 1.0),
        (0.9, 0.06, 0.16, "#171021", 1.2),
    ]
    sky_rng = random.Random(23)
    body.append(skyline(sky_rng, w, h, rows, lambda x, r: 0.07 if r else 0.0, windows))
    if t is not None:  # some windows switch back on and off as the city wakes
        flick = Windows()
        for (color, op), d in windows.groups.items():
            for i, sub in enumerate(d):
                if math.sin(2 * math.pi * (t + i * 0.137)) > -0.2:
                    flick.groups.setdefault((color, op), []).append(sub)
        windows = flick
    body.append(windows.render())
    deck = 0.86 * h
    body.append(rect(0, 0.88 * h, w, 0.12 * h, "#1d1529"))
    for i in range(10):
        rw = 0.3 * w * (1 - i / 12)
        body.append(
            rect(
                0.62 * w - rw / 2,
                0.895 * h + i * 11,
                rw,
                3,
                "#ffc58a",
                f' opacity="{0.5 * (1 - i / 10):.2f}" rx="1.5"',
            )
        )
    pillars = "".join(f"M{x},{n(deck)}h12V{n(h)}h-12z" for x in range(10, int(w) + 90, 96))
    body.append(f'<path d="{pillars}" fill="#120c1a"/>')
    cars, car_w = 5, 150
    train_len = cars * (car_w + 6)
    tx = -train_len + (w + train_len) * (t if t is not None else 0.42)
    train = []
    for c in range(cars):
        x = tx + c * (car_w + 6)
        train.append(rect(x, deck - 34, car_w, 30, "#1b1426", ' rx="7"'))
        train.append(rect(x + 10, deck - 27, car_w - 20, 9, "#ffd58a", ' rx="3" opacity="0.9"'))
    body.append("".join(train))
    body.append(rect(0, deck - 4, w, 12, "#0e0914"))
    return svg(w, h, "".join(body), defs, size=size)


def tower(x: float, base: float, ht: float) -> tuple[str, list[tuple[float, float]]]:
    """A lattice transmission tower; returns path data and its wire points."""
    top, bw, tw = base - ht, ht * 0.32, ht * 0.06

    def half(y: float) -> float:
        return tw / 2 + (bw - tw) / 2 * (y - top) / ht

    d = [
        f"M{n(x - bw / 2)},{n(base)}L{n(x - tw / 2)},{n(top)}M{n(x + bw / 2)},{n(base)}L{n(x + tw / 2)},{n(top)}"
    ]
    steps = 9
    for i in range(steps):
        y0, y1 = base - ht * i / steps, base - ht * (i + 1) / steps
        d.append(
            f"M{n(x - half(y0))},{n(y0)}L{n(x + half(y1))},{n(y1)}M{n(x + half(y0))},{n(y0)}L{n(x - half(y1))},{n(y1)}"
        )
    tips = []
    for frac, arm in ((0.74, 0.24), (0.86, 0.19), (0.97, 0.12)):
        y = base - ht * frac
        d.append(f"M{n(x - ht * arm)},{n(y)}L{n(x + ht * arm)},{n(y)}")
        for sx in (-1, 1):
            tx = x + sx * ht * arm
            d.append(f"M{n(tx)},{n(y)}v10")
            tips.append((tx, y + 10))
    return "".join(d), tips


def signal_substation(w: float = W, h: float = H) -> str:
    rng = random.Random(24)
    defs = (
        linear("sky", [(0, "#090d17"), (0.55, "#281a22"), (0.85, "#6b2b22")])
        + radial("fire", [(0, "#ff9a3d", 0.8), (0.35, "#ff5a2f", 0.32), (1, "#ff5a2f", 0)])
        + blur("smoke", 30)
    )
    body = [rect(0, 0, w, h, "url(#sky)"), stars(rng, 30, 0, 0, w, 0.3 * h, rmax=1.1)]
    fx, fy = 0.72 * w, 0.74 * h
    body.append(f'<circle cx="{n(fx)}" cy="{n(fy)}" r="{n(0.55 * w)}" fill="url(#fire)"/>')
    puffs = []
    for i in range(18):
        k = i / 17
        x, y = fx - k * 0.22 * w + rng.uniform(-30, 30), fy - 0.06 * h - k * 0.55 * h
        r = 50 + k * 120
        puffs.append(
            f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="{n(r)}" ry="{n(r * 0.7)}" fill="{mix("#3d2e33", "#1d1820", k)}" opacity="{0.75 - 0.35 * k:.2f}"/>'
        )
    body.append(f'<g filter="url(#smoke)">{"".join(puffs)}</g>')
    paths, wires = [], []
    prev: list[tuple[float, float]] | None = None
    for x, ht in (
        (0.16 * w, 0.52 * h),
        (0.5 * w, 0.4 * h),
        (0.84 * w, 0.31 * h),
        (1.12 * w, 0.25 * h),
    ):
        d, tips = tower(x, 0.84 * h, ht)
        paths.append(d)
        if prev:
            for (ax, ay), (bx, by) in zip(prev, tips, strict=True):
                sag = abs(bx - ax) * 0.12
                wires.append(
                    f"M{n(ax)},{n(ay)}Q{n((ax + bx) / 2)},{n((ay + by) / 2 + sag)} {n(bx)},{n(by)}"
                )
        prev = tips
    body.append(f'<path d="{"".join(paths)}" stroke="#04060b" stroke-width="2.6" fill="none"/>')
    body.append(f'<path d="{"".join(wires)}" stroke="#04060b" stroke-width="1.4" fill="none"/>')
    for x0, bw, bh in ((0.6, 0.1, 0.07), (0.7, 0.14, 0.1), (0.86, 0.09, 0.06)):
        body.append(rect(x0 * w, 0.84 * h - bh * h, bw * w, bh * h, "#04060b", ' rx="4"'))
    for dx, fh, color in ((-20, 70, "#ff6a2f"), (12, 54, "#ff9a3d"), (0, 34, "#ffd27a")):
        x, y = 0.77 * w + dx, 0.74 * h
        body.append(
            f'<path d="M{n(x)},{n(y - fh)} C{n(x + 22)},{n(y - fh * 0.4)} {n(x + 18)},{n(y)} {n(x)},{n(y)} C{n(x - 18)},{n(y)} {n(x - 22)},{n(y - fh * 0.4)} {n(x)},{n(y - fh)}Z" fill="{color}"/>'
        )
    for _ in range(36):
        x, y = fx + rng.gauss(0, 50), fy - rng.uniform(0.05, 0.4) * h
        body.append(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(rng.uniform(1, 2.4))}" fill="#ffb15c" opacity="{rng.uniform(0.3, 0.9):.2f}"/>'
        )
    body.append(rect(0, 0.84 * h, w, 0.16 * h, "#04060b"))
    return svg(w, h, "".join(body), defs)


def _inside(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    hit = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1], strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def signal_map(w: float = W, h: float = H) -> str:
    rng = random.Random(25)
    zone = []
    for i in range(10):
        a = i / 10 * 2 * math.pi
        r = 0.22 * w * rng.uniform(0.8, 1.15)
        zone.append((0.5 * w + r * math.cos(a), 0.4 * h + r * math.sin(a) * 1.15))
    zone_pts = " ".join(f"{n(x)},{n(y)}" for x, y in zone)
    defs = (
        '<pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="5" height="14" fill="#ff5a5f" opacity="0.35"/></pattern>' + blur("b6", 6)
    )
    body = [rect(0, 0, w, h, "#0b121c")]
    blocks = []
    for i in range(-3, 16):
        for j in range(-3, 24):
            fill = "#15302a" if rng.random() < 0.07 else "#142030"
            blocks.append(
                f'<rect x="{i * 66}" y="{j * 66}" width="56" height="56" rx="5" fill="{fill}"/>'
            )
    body.append(f'<g transform="rotate(-12 {n(w / 2)} {n(h / 2)})">{"".join(blocks)}</g>')
    body.append(
        f'<path d="M{n(-0.1 * w)},{n(0.18 * h)} C{n(0.3 * w)},{n(0.3 * h)} {n(0.1 * w)},{n(0.62 * h)} {n(0.55 * w)},{n(0.7 * h)} S{n(0.9 * w)},{n(0.9 * h)} {n(1.1 * w)},{n(0.95 * h)}" stroke="#10304a" stroke-width="64" fill="none" stroke-linecap="round"/>'
    )
    for x0, y0, x1, y1 in (
        (-0.1, 0.55, 1.1, 0.2),
        (0.2, -0.05, 0.65, 1.05),
        (-0.1, 0.85, 1.1, 0.62),
    ):
        body.append(
            f'<path d="M{n(x0 * w)},{n(y0 * h)}L{n(x1 * w)},{n(y1 * h)}" stroke="#223249" stroke-width="9"/>'
        )
    lights = []
    for _ in range(420):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        if not _inside(x, y, zone):
            lights.append(
                f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(rng.uniform(1.2, 2.6))}" opacity="{rng.uniform(0.35, 0.85):.2f}"/>'
            )
    body.append(f'<g fill="#ffcf73">{"".join(lights)}</g>')
    body.append(
        f'<polygon points="{zone_pts}" fill="#ff5a5f" opacity="0.14"/><polygon points="{zone_pts}" fill="url(#hatch)"/>'
    )
    body.append(
        f'<polygon points="{zone_pts}" fill="none" stroke="#ff5a5f" stroke-width="3.5" stroke-dasharray="12 9" stroke-linejoin="round"/>'
    )
    px, py = 0.5 * w, 0.4 * h
    body.append(
        f'<ellipse cx="{n(px)}" cy="{n(py + 6)}" rx="18" ry="6" fill="#000" opacity="0.5" filter="url(#b6)"/>'
    )
    body.append(
        f'<path d="M{n(px)},{n(py)} C{n(px - 12)},{n(py - 22)} {n(px - 30)},{n(py - 36)} {n(px - 30)},{n(py - 56)} A30,30 0 1 1 {n(px + 30)},{n(py - 56)} C{n(px + 30)},{n(py - 36)} {n(px + 12)},{n(py - 22)} {n(px)},{n(py)}Z" fill="#ff5a5f"/>'
    )
    body.append(
        f'<path d="M{n(px + 4)},{n(py - 76)} L{n(px - 10)},{n(py - 54)} H{n(px)} L{n(px - 4)},{n(py - 36)} L{n(px + 10)},{n(py - 58)} H{n(px)}Z" fill="#fff"/>'
    )
    return svg(w, h, "".join(body), defs)


def signal_transit(w: float = W, h: float = H) -> str:
    sx, sy = w / 720, h / 1280
    lines = {
        "#ff5a5f": [(-20, 380), (220, 380), (420, 580), (420, 900), (560, 1040), (740, 1040)],
        "#f2b632": [(-20, 700), (180, 700), (360, 520), (740, 520)],
        "#3fb1ce": [(300, -20), (300, 300), (520, 520), (520, 760), (740, 980)],
        "#8bc34a": [(120, 1300), (120, 980), (300, 800), (560, 800), (740, 620)],
        "#b388ff": [(740, 240), (560, 240), (420, 380), (160, 640)],
    }

    def pts(seq: list[tuple[float, float]]) -> str:
        return " ".join(f"{n(x * sx)},{n(y * sy)}" for x, y in seq)

    body = [rect(0, 0, w, h, "#0c1320")]
    grid = "".join(f"M{x},0V{h}" for x in range(0, int(w) + 1, 40)) + "".join(
        f"M0,{y}H{w}" for y in range(0, int(h) + 1, 40)
    )
    body.append(f'<path d="{grid}" stroke="#131c2b" stroke-width="1"/>')
    body.append(
        f'<polyline points="{pts([(160, 640), (160, 880)])}" fill="none" stroke="#56607a" stroke-width="12" stroke-dasharray="4 14" stroke-linecap="round"/>'
    )
    for color, seq in lines.items():
        body.append(
            f'<polyline points="{pts(seq)}" fill="none" stroke="{color}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    stations = set()
    for seq in lines.values():
        for (ax, ay), (bx, by) in zip(seq, seq[1:], strict=False):
            stations.add((ax, ay))
            stations.add(((ax + bx) / 2, (ay + by) / 2))
    for x, y in sorted(stations):
        if 0 < x < 720 and 0 < y < 1280:
            body.append(
                f'<circle cx="{n(x * sx)}" cy="{n(y * sy)}" r="9" fill="#f8f5f1" stroke="#0c1320" stroke-width="4"/>'
            )
    for x, y in ((420, 580), (520, 520), (300, 800)):
        body.append(
            f'<rect x="{n(x * sx - 16)}" y="{n(y * sy - 16)}" width="32" height="32" rx="16" fill="#f8f5f1" stroke="#0c1320" stroke-width="5"/>'
        )
    body.append(
        f'<circle cx="{n(160 * sx)}" cy="{n(880 * sy)}" r="9" fill="#0c1320" stroke="#56607a" stroke-width="4"/>'
    )
    return svg(w, h, "".join(body))


def signal_switchgear(w: float = W, h: float = H) -> str:
    rng = random.Random(26)
    defs = (
        linear("wall", [(0, "#151c27"), (1, "#0d121a")])
        + linear("steel", [(0, "#2e394a"), (1, "#1a212c")], x2=1, y2=0.3)
        + '<pattern id="hazard" width="36" height="36" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="18" height="36" fill="#f2b632"/><rect x="18" width="18" height="36" fill="#111"/></pattern>'
        + blur("b4", 4)
        + blur("b30", 30)
    )
    body = [rect(0, 0, w, h, "url(#wall)")]
    cols = 3
    cw = w / cols
    for i in range(cols):
        x, y0, y1 = i * cw + 10, 0.06 * h, 0.82 * h
        body.append(
            rect(
                x, y0, cw - 20, y1 - y0, "url(#steel)", ' rx="6" stroke="#3b475b" stroke-width="2"'
            )
        )
        for k in range(3):
            dy = y0 + k * (y1 - y0) / 3
            body.append(
                f'<path d="M{n(x + 12)},{n(dy + 12)}h{n(cw - 44)}" stroke="#0e131a" stroke-width="3"/>'
            )
            dcx, dcy = x + cw * 0.32, dy + 0.11 * h
            body.append(
                f'<circle cx="{n(dcx)}" cy="{n(dcy)}" r="30" fill="#0e131a" stroke="#5a6680" stroke-width="3"/>'
            )
            ticks = "".join(
                f"M{n(dcx + 22 * math.cos(a))},{n(dcy + 22 * math.sin(a))}L{n(dcx + 27 * math.cos(a))},{n(dcy + 27 * math.sin(a))}"
                for a in [math.radians(150 + 24 * j) for j in range(11)]
            )
            body.append(f'<path d="{ticks}" stroke="#8b97ad" stroke-width="2"/>')
            a = math.radians(rng.uniform(170, 370))
            body.append(
                f'<path d="M{n(dcx)},{n(dcy)}L{n(dcx + 22 * math.cos(a))},{n(dcy + 22 * math.sin(a))}" stroke="#ff5a5f" stroke-width="3" stroke-linecap="round"/>'
            )
            for j, color in enumerate(rng.sample(["#3ddc84", "#3ddc84", "#f2b632", "#ff5a5f"], 3)):
                lx, ly = x + cw * 0.62 + j * 22, dy + 0.09 * h
                body.append(
                    f'<circle cx="{n(lx)}" cy="{n(ly)}" r="10" fill="{color}" opacity="0.45" filter="url(#b4)"/><circle cx="{n(lx)}" cy="{n(ly)}" r="5" fill="{color}"/>'
                )
            vents = "".join(
                f"M{n(x + cw * 0.58)},{n(dy + 0.15 * h + v * 9)}h{n(cw * 0.26)}" for v in range(5)
            )
            body.append(
                f'<path d="{vents}" stroke="#0e131a" stroke-width="3.5" stroke-linecap="round"/>'
            )
            body.append(rect(x + cw - 42, dy + 0.07 * h, 9, 0.08 * h, "#8a94a6", ' rx="4"'))
    cables = "".join(
        f'<path d="M{n(rng.uniform(0.05, 0.95) * w)},{n(0.82 * h)} C{n(rng.uniform(0, 1) * w)},{n(0.9 * h)} {n(rng.uniform(0, 1) * w)},{n(0.92 * h)} {n(rng.uniform(-0.1, 1.1) * w)},{n(h + 20)}" '
        f'stroke="#06080c" stroke-width="{n(rng.uniform(6, 12))}" fill="none"/>'
        for _ in range(7)
    )
    body.append(rect(0, 0.82 * h, w, 0.18 * h, "#0a0e14"))
    body.append(rect(0, 0.835 * h, w, 26, "url(#hazard)", ' opacity="0.9"'))
    body.append(cables)
    body.append(
        f'<path d="M{n(-0.2 * w)},{n(-0.1 * h)} L{n(0.25 * w)},{n(-0.1 * h)} L{n(1.1 * w)},{n(0.75 * h)} L{n(0.5 * w)},{n(0.95 * h)}Z" fill="#fff6dc" opacity="0.07" filter="url(#b30)"/>'
    )
    return svg(w, h, "".join(body), defs)


def logo_signal_desk() -> str:
    def arc(r: float) -> str:
        a0, a1 = math.radians(215), math.radians(325)
        x0, y0 = 96 + r * math.cos(a0), 112 + r * math.sin(a0)
        x1, y1 = 96 + r * math.cos(a1), 112 + r * math.sin(a1)
        return f"M{n(x0)},{n(y0)} A{r},{r} 0 0 1 {n(x1)},{n(y1)}"

    return svg(
        192,
        192,
        '<rect width="192" height="192" rx="44" fill="#101820"/>'
        f'<path d="{arc(36)} {arc(62)}" stroke="#f8f5f1" stroke-width="11" stroke-linecap="round" fill="none"/>'
        '<circle cx="96" cy="112" r="15" fill="#ff5a5f"/>'
        '<path d="M96,127 V152" stroke="#ff5a5f" stroke-width="10" stroke-linecap="round"/>',
    )


# ---------------------------------------------------------------------------
# Market Edit (shopping_story, MARKET_THEME)
# ---------------------------------------------------------------------------


def _screen_defs(id_: str, colors: tuple[str, str, str]) -> str:
    return linear(id_, [(0, colors[0]), (0.5, colors[1]), (1, colors[2])], x2=1, y2=1)


def monitor(cx: float, top: float, width: float, screen: str, foot_y: float) -> str:
    """A monitor on a stand; *screen* is a gradient id."""
    sh = width * 9 / 16
    x = cx - width / 2
    waves = (
        f'<path d="M{n(x + 8)},{n(top + sh * 0.7)} C{n(x + width * 0.3)},{n(top + sh * 0.45)} {n(x + width * 0.6)},{n(top + sh * 0.95)} {n(x + width - 8)},{n(top + sh * 0.55)} V{n(top + sh - 8)} H{n(x + 8)}Z" fill="#fff" opacity="0.13"/>'
        f'<path d="M{n(x + 8)},{n(top + sh * 0.82)} C{n(x + width * 0.35)},{n(top + sh * 0.7)} {n(x + width * 0.65)},{n(top + sh)} {n(x + width - 8)},{n(top + sh * 0.75)} V{n(top + sh - 8)} H{n(x + 8)}Z" fill="#000" opacity="0.18"/>'
    )
    return (
        rect(cx - width * 0.035, top + sh - 4, width * 0.07, foot_y - top - sh, "#2c2a28")
        + f'<path d="M{n(cx - width * 0.16)},{n(foot_y + 6)} L{n(cx - width * 0.1)},{n(foot_y - 4)} H{n(cx + width * 0.1)} L{n(cx + width * 0.16)},{n(foot_y + 6)}Z" fill="#3a3734"/>'
        + rect(x, top, width, sh, "#0c0c0c", ' rx="10"')
        + rect(x + 8, top + 8, width - 16, sh - 16, f"url(#{screen})", ' rx="4"')
        + waves
        + f'<path d="M{n(x + width * 0.55)},{n(top + 8)} L{n(x + width * 0.75)},{n(top + 8)} L{n(x + width * 0.45)},{n(top + sh - 8)} L{n(x + width * 0.25)},{n(top + sh - 8)}Z" fill="#fff" opacity="0.06"/>'
    )


def plant(x: float, base: float, s: float, rng: random.Random) -> str:
    leaves = []
    for i in range(9):
        a = -90 + (i - 4) * 19 + rng.uniform(-6, 6)
        ln = s * rng.uniform(0.55, 0.9)
        color = ("#4a7547", "#5f8f5a", "#77a56a")[i % 3]
        leaves.append(
            f'<ellipse cx="{n(x)}" cy="{n(base - s * 0.55 - ln / 2)}" rx="{n(s * 0.09)}" ry="{n(ln / 2)}" fill="{color}" transform="rotate({n(a + 90)} {n(x)} {n(base - s * 0.55)})"/>'
        )
    pot = f'<path d="M{n(x - s * 0.22)},{n(base - s * 0.55)} H{n(x + s * 0.22)} L{n(x + s * 0.17)},{n(base)} H{n(x - s * 0.17)}Z" fill="#b5653f"/>'
    return "".join(leaves) + pot


def market_desk(w: float = W, h: float = H) -> str:
    rng = random.Random(31)
    cx = 0.46 * w
    desk = 0.6 * h
    defs = (
        linear("wall", [(0, "#352c25"), (1, "#1d1915")])
        + linear("top", [(0, "#7a5638"), (1, "#a3754f")])
        + _screen_defs("screen", ("#f6c96f", "#d9704a", "#46295a"))
        + linear("cone", [(0, "#ffe2a3", 0.55), (1, "#ffe2a3", 0)])
        + blur("b6", 6)
        + blur("b20", 20)
    )
    body = [rect(0, 0, w, h, "url(#wall)")]
    wall = len(body)
    fx, fy, fw = 0.08 * w, 0.1 * h, 0.24 * w
    body.append(rect(fx, fy, fw, fw * 1.3, "#d9a441", ' rx="3"'))
    body.append(rect(fx + 8, fy + 8, fw - 16, fw * 1.3 - 16, "#efe5d2"))
    body.append(
        f'<circle cx="{n(fx + fw * 0.5)}" cy="{n(fy + fw * 0.5)}" r="{n(fw * 0.22)}" fill="#d9704a"/>'
    )
    body.append(
        f'<path d="M{n(fx + 8)},{n(fy + fw * 1.3 - 8)} Q{n(fx + fw / 2)},{n(fy + fw * 0.55)} {n(fx + fw - 8)},{n(fy + fw * 1.3 - 8)}Z" fill="#2f4a46"/>'
    )
    sx, sy = 0.64 * w, 0.17 * h
    body.append(rect(sx, sy, 0.32 * w, 8, "#5a4130"))
    bx = sx + 14
    for bw, bh, c in (
        (16, 58, "#d9a441"),
        (12, 66, "#2f4a46"),
        (18, 52, "#b5653f"),
        (14, 62, "#efe5d2"),
    ):
        body.append(rect(bx, sy - bh, bw, bh, c, ' rx="2"'))
        bx += bw + 3
    body.append(plant(sx + 0.24 * w, sy, 0.1 * w, rng))
    lx, ly = 0.8 * w, 0.29 * h
    body.append(
        f'<path d="M{n(lx - 10)},{n(ly)} L{n(0.28 * w)},{n(desk + 0.02 * h)} L{n(0.98 * w)},{n(desk + 0.02 * h)}Z" fill="url(#cone)" filter="url(#b6)"/>'
    )
    body.append(rect(0, desk - 0.06 * h, w, 0.08 * h, "url(#top)"))
    body.append(rect(0, desk + 0.02 * h, w, 0.012 * h, "#4a3222"))
    body.append(rect(0, desk + 0.032 * h, w, h, "#120f0d"))
    body.append(
        f'<ellipse cx="{n(0.63 * w)}" cy="{n(desk - 0.015 * h)}" rx="{n(0.3 * w)}" ry="{n(0.03 * h)}" fill="#ffe2a3" opacity="0.25" filter="url(#b20)"/>'
    )
    body.append(
        f'<ellipse cx="{n(cx)}" cy="{n(desk - 0.03 * h)}" rx="{n(0.2 * w)}" ry="10" fill="#000" opacity="0.35" filter="url(#b6)"/>'
    )
    body.append(monitor(cx, 0.24 * h, 0.58 * w, "screen", desk - 0.035 * h))
    kx, ky, kw = cx - 0.19 * w, desk - 0.02 * h, 0.38 * w
    body.append(rect(kx, ky, kw, 0.018 * h, "#2a2826", ' rx="5"'))
    keys = "".join(
        f"M{n(kx + 6 + i * (kw - 12) / 14)},{n(ky + 5)}h{n((kw - 12) / 14 - 3)}v{n(0.018 * h - 10)}h{n(-((kw - 12) / 14 - 3))}z"
        for i in range(14)
    )
    body.append(f'<path d="{keys}" fill="#e9e1d1"/>')
    body.append(
        f'<ellipse cx="{n(kx + kw + 0.06 * w)}" cy="{n(ky + 0.01 * h)}" rx="{n(0.025 * w)}" ry="{n(0.01 * h)}" fill="#e9e1d1"/>'
    )
    mx, mw = 0.82 * w, 0.075 * w
    body.append(
        f'<path d="M{n(mx + mw)},{n(desk - 0.05 * h)} a14,14 0 1 1 0,28" stroke="#efe5d2" stroke-width="7" fill="none"/>'
    )
    body.append(rect(mx, desk - 0.065 * h, mw, 0.05 * h, "#efe5d2", ' rx="6"'))
    for i in range(2):
        x = mx + mw * (0.3 + 0.4 * i)
        body.append(
            f'<path d="M{n(x)},{n(desk - 0.075 * h)} c-10,-14 10,-22 0,-38 c-10,-14 10,-22 0,-34" stroke="#fff" stroke-width="3" fill="none" opacity="0.25"/>'
        )
    body.append(plant(0.12 * w, desk - 0.02 * h, 0.19 * w, rng))
    body.append(
        f'<ellipse cx="{n(0.9 * w)}" cy="{n(desk - 0.022 * h)}" rx="{n(0.06 * w)}" ry="8" fill="#2a2522"/>'
    )
    body.append(
        f'<path d="M{n(0.9 * w)},{n(desk - 0.025 * h)} L{n(0.94 * w)},{n(0.42 * h)} L{n(0.84 * w)},{n(ly + 0.01 * h)}" stroke="#d9a441" stroke-width="7" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
    )
    body.append(
        f'<path d="M{n(lx + 22)},{n(ly - 18)} L{n(lx + 38)},{n(ly + 4)} L{n(lx - 14)},{n(ly + 12)} L{n(lx - 20)},{n(ly)}Z" fill="#b8862f"/>'
    )
    body.append(
        f'<circle cx="{n(lx - 2)}" cy="{n(ly + 8)}" r="16" fill="#fff4d6" opacity="0.7" filter="url(#b6)"/>'
    )
    # Lift the scene so the desk sits above the title block, not behind it
    body[wall:] = [f'<g transform="translate(0,{n(-0.07 * h)})">', *body[wall:], "</g>"]
    return svg(w, h, "".join(body), defs)


def market_monitor(w: float = W, h: float = H) -> str:
    defs = (
        radial("bg", [(0, "#5c4b3c"), (0.5, "#2a231e"), (1, "#131110")], cy=0.3, r=0.8)
        + _screen_defs("screen", ("#ffd27a", "#e0674a", "#2c1d50"))
        + linear("floor", [(0, "#2d2620"), (1, "#121010")])
        + blur("b10", 10)
        + blur("b40", 40)
    )
    body = [rect(0, 0, w, h, "url(#bg)"), rect(0, 0.56 * h, w, 0.44 * h, "url(#floor)")]
    body.append(
        f'<ellipse cx="{n(w / 2)}" cy="{n(0.58 * h)}" rx="{n(0.45 * w)}" ry="{n(0.05 * h)}" fill="#e0674a" opacity="0.2" filter="url(#b40)"/>'
    )
    body.append(
        f'<ellipse cx="{n(w / 2)}" cy="{n(0.565 * h)}" rx="{n(0.2 * w)}" ry="14" fill="#000" opacity="0.55" filter="url(#b10)"/>'
    )
    body.append(monitor(w / 2, 0.15 * h, 0.86 * w, "screen", 0.555 * h))
    return svg(w, h, "".join(body), defs)


def market_compare(w: float = W, h: float = H) -> str:
    defs = (
        linear("bg", [(0, "#3a2f27"), (0.5, "#221d19"), (1, "#1b1f26")], x2=1, y2=0)
        + _screen_defs("warm", ("#ffd27a", "#e0674a", "#4a2a50"))
        + _screen_defs("cool", ("#9fd3e6", "#4f7fb8", "#1f2a52"))
        + linear("top", [(0, "#6e4d33"), (1, "#8f6545")])
        + blur("b8", 8)
    )
    desk = 0.5 * h
    body = [
        rect(0, 0, w, h, "url(#bg)"),
        rect(0, desk, w, 0.05 * h, "url(#top)"),
        rect(0, desk + 0.05 * h, w, h, "#121010"),
    ]
    for cx, width, scr in ((0.29 * w, 0.48 * w, "warm"), (0.75 * w, 0.38 * w, "cool")):
        body.append(
            f'<ellipse cx="{n(cx)}" cy="{n(desk + 0.015 * h)}" rx="{n(width * 0.3)}" ry="9" fill="#000" opacity="0.4" filter="url(#b8)"/>'
        )
        body.append(
            monitor(cx, desk - 0.06 * h - width * 9 / 16 - 0.1 * h, width, scr, desk + 0.012 * h)
        )
    return svg(w, h, "".join(body), defs)


def market_keyboard(w: float = W, h: float = H) -> str:
    rng = random.Random(34)
    defs = linear("alu", [(0, "#d3cec5"), (1, "#8e8981")], x2=0.3, y2=1) + blur("b12", 12)
    body = [rect(0, 0, w, h, "#4a3222")]
    grain = "".join(
        f'<path d="M-10,{n(y)} C{n(w * 0.3)},{n(y + rng.uniform(-14, 14))} {n(w * 0.7)},{n(y + rng.uniform(-14, 14))} {n(w + 10)},{n(y + rng.uniform(-8, 8))}" '
        f'stroke="{rng.choice(["#5a3d2a", "#3d281b"])}" stroke-width="{n(rng.uniform(1, 4))}" fill="none" opacity="0.6"/>'
        for y in [i * h / 60 + rng.uniform(-6, 6) for i in range(60)]
    )
    body.append(grain)
    cx, cy = w / 2, 0.2 * h
    mw, mh = 1.0 * w, 0.44 * w
    kb_w, kb_h = 0.84 * w, 0.32 * w
    pad = 14
    unit = (kb_w - 2 * pad) / 15
    rows = [
        [1] * 13 + [2],
        [1.5] + [1] * 12 + [1.5],
        [1.75] + [1] * 11 + [2.25],
        [2.25] + [1] * 10 + [2.75],
        [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25],
    ]
    kh = (kb_h - 2 * pad) / 5
    keys = []
    x0, y0 = cx - kb_w / 2 + pad, cy - kb_h / 2 + pad
    for r, row in enumerate(rows):
        x = x0
        for i, size in enumerate(row):
            accent = (r, i) in ((0, 0), (2, len(row) - 1), (4, 3))
            mod = size > 1 and not accent
            base = "#b98a33" if accent else ("#9e978b" if mod else "#d8cfbf")
            face = "#d9a441" if accent else ("#b5aea1" if mod else "#f3ecdf")
            kw = unit * size - 4
            keys.append(rect(x + 2, y0 + r * kh + 2, kw, kh - 4, base, ' rx="5"'))
            keys.append(rect(x + 5, y0 + r * kh + 3.5, kw - 6, kh - 10, face, ' rx="4"'))
            x += unit * size
    inner = (
        rect(cx - mw / 2, cy - mh / 2, mw, mh, "#1c1c1c", ' rx="18"')
        + rect(
            cx - mw / 2 + 10,
            cy - mh / 2 + 10,
            mw - 20,
            mh - 20,
            "none",
            ' rx="12" stroke="#d9a441" stroke-width="2" stroke-dasharray="7 6" opacity="0.75"',
        )
        + rect(
            cx - kb_w / 2,
            cy - kb_h / 2 + 16,
            kb_w,
            kb_h,
            "#000",
            ' rx="16" opacity="0.5" filter="url(#b12)"',
        )
        + rect(cx - kb_w / 2, cy - kb_h / 2, kb_w, kb_h, "url(#alu)", ' rx="16"')
        + "".join(keys)
    )
    body.append(
        f'<path d="M{n(cx + kb_w * 0.3)},{n(cy - kb_h / 2)} C{n(cx + kb_w * 0.3)},{n(0.12 * h)} {n(0.95 * w)},{n(0.1 * h)} {n(0.9 * w)},-10" stroke="#d9a441" stroke-width="7" fill="none"/>'
    )
    body.append(f'<g transform="rotate(-6 {n(cx)} {n(cy)})">{inner}</g>')
    return svg(w, h, "".join(body), defs)


def market_flatlay(w: float = W, h: float = H) -> str:
    rng = random.Random(35)
    defs = blur("b10", 10) + _screen_defs("phone", ("#ffd27a", "#e0674a", "#2c1d50"))
    body = [rect(0, 0, w, h, "#3b2a1f")]
    grain = "".join(
        f'<path d="M-10,{n(y)} C{n(w * 0.4)},{n(y + rng.uniform(-10, 10))} {n(w * 0.6)},{n(y + rng.uniform(-10, 10))} {n(w + 10)},{n(y)}" stroke="#2f2118" stroke-width="2" fill="none" opacity="0.6"/>'
        for y in [i * h / 45 for i in range(45)]
    )
    body.append(grain)

    def shadowed(shape: str, dx: float = 8, dy: float = 12) -> str:
        return f'<g transform="translate({dx},{dy})" opacity="0.45" filter="url(#b10)" fill="#000">{shape}</g>'

    nx, ny = 0.36 * w, 0.3 * h
    book = rect(nx - 150, ny - 110, 300, 220, "#efe7d8", ' rx="6"')
    lines = "".join(
        f"M{n(nx - 130 + (0 if i < 9 else 160))},{n(ny - 80 + (i % 9) * 20)}h120" for i in range(18)
    )
    body.append(
        f'<g transform="rotate(7 {n(nx)} {n(ny)})">{shadowed(book)}{book}<path d="M{n(nx)},{n(ny - 110)}V{n(ny + 110)}" stroke="#cbbfa9" stroke-width="3"/><path d="{lines}" stroke="#c9bfae" stroke-width="2"/>'
        f'<path d="M{n(nx - 120)},{n(ny - 80)} l8,8 16,-16 M{n(nx - 120)},{n(ny - 40)} l8,8 16,-16" stroke="#d9704a" stroke-width="4" fill="none"/></g>'
    )
    body.append(
        f'<g transform="rotate(-28 {n(nx + 190)} {n(ny + 60)})"><rect x="{n(nx + 110)}" y="{n(ny + 54)}" width="170" height="11" rx="5" fill="#d9a441"/><path d="M{n(nx + 280)},{n(ny + 54)} l18,5.5 -18,5.5Z" fill="#2a2522"/></g>'
    )
    cx, cy = 0.78 * w, 0.16 * h
    body.append(
        f'<circle cx="{n(cx + 8)}" cy="{n(cy + 12)}" r="82" fill="#000" opacity="0.45" filter="url(#b10)"/><circle cx="{n(cx)}" cy="{n(cy)}" r="82" fill="#e9e2d6"/>'
        f'<circle cx="{n(cx)}" cy="{n(cy)}" r="56" fill="#f7f2ea"/><circle cx="{n(cx)}" cy="{n(cy)}" r="46" fill="#3b2416"/><circle cx="{n(cx)}" cy="{n(cy)}" r="40" fill="none" stroke="#a0703f" stroke-width="6" opacity="0.8"/>'
    )
    px, py = 0.78 * w, 0.5 * h
    phone = rect(px - 60, py - 120, 120, 240, "#151515", ' rx="20"')
    body.append(
        f'<g transform="rotate(-14 {n(px)} {n(py)})">{shadowed(phone)}{phone}{rect(px - 52, py - 110, 104, 220, "url(#phone)", ' rx="14"')}</g>'
    )
    tx, ty = 0.18 * w, 0.66 * h
    leaves = "".join(
        f'<ellipse cx="{n(tx)}" cy="{n(ty - 60)}" rx="24" ry="62" fill="{("#4a7547", "#5f8f5a", "#77a56a")[i % 3]}" transform="rotate({i * 40 + rng.uniform(-8, 8):.0f} {n(tx)} {n(ty)})"/>'
        for i in range(9)
    )
    body.append(
        f'<circle cx="{n(tx + 8)}" cy="{n(ty + 12)}" r="70" fill="#000" opacity="0.45" filter="url(#b10)"/><circle cx="{n(tx)}" cy="{n(ty)}" r="70" fill="#b5653f"/>{leaves}'
    )
    hx, hy = 0.6 * w, 0.75 * h
    body.append(
        f'<path d="M{n(hx - 90)},{n(hy)} A90,90 0 0 1 {n(hx + 90)},{n(hy)}" stroke="#222" stroke-width="18" fill="none" stroke-linecap="round"/>'
    )
    for sx in (-1, 1):
        body.append(
            f'<ellipse cx="{n(hx + sx * 90)}" cy="{n(hy + 26)}" rx="34" ry="46" fill="#2b2b2b"/><ellipse cx="{n(hx + sx * 90)}" cy="{n(hy + 26)}" rx="20" ry="30" fill="#d9a441"/>'
        )
    return svg(w, h, "".join(body), defs)


def market_night(w: float = W, h: float = H) -> str:
    rng = random.Random(36)
    defs = (
        linear("wall", [(0, "#1a1714"), (1, "#0f0d0b")])
        + linear("night", [(0, "#0d1b33"), (1, "#2a3c63")])
        + linear("cone", [(0, "#ffd88a", 0.6), (1, "#ffd88a", 0)])
        + blur("b8", 8)
        + blur("b30", 30)
    )
    desk = 0.64 * h
    wx, wy, ww, wh = 0.08 * w, 0.08 * h, 0.5 * w, 0.32 * h
    body = [rect(0, 0, w, h, "url(#wall)"), rect(wx, wy, ww, wh, "url(#night)")]
    body.append(
        f'<circle cx="{n(wx + ww * 0.72)}" cy="{n(wy + wh * 0.25)}" r="22" fill="#f4efe6"/>'
    )
    body.append(stars(rng, 25, wx, wy, wx + ww, wy + wh * 0.6, rmax=1.2))
    city = Windows()
    body.append(
        f'<svg x="{n(wx)}" y="{n(wy)}" width="{n(ww)}" height="{n(wh)}" viewBox="0 0 {n(ww)} {n(wh)}">'
        + skyline(rng, ww, wh, [(1.0, 0.25, 0.55, "#0a1222", 0.7)], lambda x, r: 0.25, city)
        + city.render()
        + "</svg>"
    )
    body.append(
        f'<path d="M{n(wx + ww / 2)},{n(wy)}V{n(wy + wh)}M{n(wx)},{n(wy + wh / 2)}H{n(wx + ww)}" stroke="#2a241f" stroke-width="10"/>'
    )
    body.append(rect(wx, wy, ww, wh, "none", ' stroke="#2a241f" stroke-width="14"'))
    lx, ly = 0.78 * w, 0.36 * h
    body.append(
        f'<path d="M{n(lx)},{n(ly)} L{n(0.42 * w)},{n(desk + 0.01 * h)} L{n(1.05 * w)},{n(desk + 0.01 * h)}Z" fill="url(#cone)" filter="url(#b8)"/>'
    )
    body.append(rect(0, desk - 0.04 * h, w, 0.05 * h, "#6e4d33"))
    body.append(rect(0, desk + 0.01 * h, w, h, "#0b0908"))
    body.append(
        f'<ellipse cx="{n(0.74 * w)}" cy="{n(desk - 0.02 * h)}" rx="{n(0.28 * w)}" ry="{n(0.025 * h)}" fill="#ffd88a" opacity="0.35" filter="url(#b30)"/>'
    )
    body.append(
        f'<path d="M{n(0.88 * w)},{n(desk - 0.035 * h)} L{n(0.93 * w)},{n(0.46 * h)} L{n(lx + 10)},{n(ly)}" stroke="#d9a441" stroke-width="7" fill="none" stroke-linejoin="round"/>'
    )
    body.append(
        f'<path d="M{n(lx + 30)},{n(ly - 22)} L{n(lx + 44)},{n(ly + 4)} L{n(lx - 16)},{n(ly + 10)} L{n(lx - 20)},{n(ly - 4)}Z" fill="#b8862f"/>'
    )
    body.append(
        f'<circle cx="{n(lx)}" cy="{n(ly + 8)}" r="18" fill="#fff4d6" opacity="0.8" filter="url(#b8)"/>'
    )
    qx, qy = 0.2 * w, desk - 0.03 * h
    body.append(
        f'<path d="M{n(qx)},{n(qy)} L{n(qx + 0.06 * w)},{n(qy - 0.15 * h)} H{n(qx + 0.42 * w)} L{n(qx + 0.38 * w)},{n(qy)}Z" fill="#1d1d1f"/>'
    )
    body.append(
        f'<path d="M{n(qx + 0.02 * w)},{n(qy - 0.01 * h)} L{n(qx + 0.07 * w)},{n(qy - 0.14 * h)} H{n(qx + 0.4 * w)} L{n(qx + 0.36 * w)},{n(qy - 0.01 * h)}Z" fill="#33405e" opacity="0.9"/>'
    )
    body.append(rect(qx - 0.04 * w, qy, 0.46 * w, 10, "#2a2a2c", ' rx="4"'))
    return svg(w, h, "".join(body), defs)


def logo_market_edit() -> str:
    return svg(
        192,
        192,
        '<rect width="192" height="192" rx="44" fill="#171717"/>'
        '<path d="M58,52 H110 L150,92 L100,142 L58,100Z" fill="#d9a441" stroke="#d9a441" stroke-width="12" stroke-linejoin="round"/>'
        '<circle cx="84" cy="78" r="10" fill="#171717"/>',
    )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

SCENES: dict[str, dict[str, Scene]] = {
    "ca_backpacking": {
        "dawn": summit_dawn,
        "forest": summit_forest,
        "granite": summit_granite,
        "camp": summit_camp,
        "twilight": summit_twilight,
        "topo": summit_topo,
        "alpenglow": summit_alpenglow,
    },
    "breaking_news": {
        "city": signal_city,
        "substation": signal_substation,
        "map": signal_map,
        "transit": signal_transit,
        "switchgear": signal_switchgear,
    },
    "shopping_story": {
        "desk": market_desk,
        "monitor": market_monitor,
        "compare": market_compare,
        "keyboard": market_keyboard,
        "flatlay": market_flatlay,
        "night": market_night,
    },
}
LOGOS = {
    "ca_backpacking": logo_trail_atlas,
    "breaking_news": logo_signal_desk,
    "shopping_story": logo_market_edit,
}
POSTERS = {
    "ca_backpacking": summit_dawn,
    "breaking_news": signal_city,
    "shopping_story": market_desk,
}
LOOPS: dict[str, tuple[Scene, float]] = {
    "ca_backpacking": (summit_dawn, 0.0),
    "breaking_news": (signal_dawn, 0.42),
}


def render(page: Page, markup: str, w: int, h: int, dest: Path, *, jpeg: bool = False) -> None:
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(f'<body style="margin:0;background:transparent">{markup}</body>')
    if jpeg:
        page.screenshot(path=str(dest), type="jpeg", quality=84)
    else:
        page.screenshot(path=str(dest), omit_background=True)


def loop_video(page: Page, scene: Scene, poster_t: float, dest: Path) -> None:
    frames = FPS * SECONDS
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(frames):
            markup = scene(t=i / frames, size=(VIDEO_W, VIDEO_H))
            render(page, markup, VIDEO_W, VIDEO_H, Path(tmp) / f"f{i:04d}.png")
        ffmpeg = shutil.which("ffmpeg") or "/opt/local/bin/ffmpeg"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-framerate",
                str(FPS),
                "-i",
                f"{tmp}/f%04d.png",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "27",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-an",
                str(dest),
            ],
            check=True,
        )
    poster = scene(t=poster_t, size=(VIDEO_W, VIDEO_H))
    render(page, poster, VIDEO_W, VIDEO_H, dest.with_name("loop-poster.jpg"), jpeg=True)


def main() -> None:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except Error:
            browser = p.chromium.launch()
        page = browser.new_page()
        for story, scenes in SCENES.items():
            out = ASSETS / story
            out.mkdir(parents=True, exist_ok=True)
            for name, scene in scenes.items():
                (out / f"{name}.svg").write_text(scene())
            logo = LOGOS[story]()
            (out / "logo.svg").write_text(logo)
            render(page, logo, 192, 192, out / "logo.png")
            cover = POSTERS[story]()  # cropped to 3:4 and 4:3 by preserveAspectRatio
            for name, (pw, ph) in (("poster", (720, 960)), ("poster-landscape", (1280, 960))):
                markup = cover.replace(
                    f'width="{W}" height="{H}"', f'width="{pw}" height="{ph}"', 1
                )
                render(page, markup, pw, ph, out / f"{name}.jpg", jpeg=True)
            if story in LOOPS:
                loop_video(page, *LOOPS[story], out / "loop.mp4")
            print(
                f"{story}: "
                + ", ".join(f"{f.name} {f.stat().st_size // 1024}K" for f in sorted(out.iterdir()))
            )
        browser.close()


if __name__ == "__main__":
    main()
