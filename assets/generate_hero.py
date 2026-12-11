"""Generate the SHEGMA hero artwork as SVG (and rasterise to PNG separately).

The image is produced deterministically so it can be regenerated. Visual
language: a dark, high-end security-research aesthetic -- charcoal background,
metallic-silver state-machine nodes connected by faint execution paths, a
fractured security boundary, and a single crimson path that threads through the
graph, crosses the break in the boundary, and reaches a previously hidden node.
No hoodies, skulls, binary rain, or neon.

Usage:
    python assets/generate_hero.py > assets/images/shegma-hero.svg
"""

from __future__ import annotations

import math
import random

W, H = 1600, 720
SEED = 7  # fixed for reproducibility

# Palette
BG_0 = "#0a0b0d"
BG_1 = "#121418"
GRID = "#1b1f26"
SILVER = "#c7cdd6"
SILVER_DIM = "#6b7482"
CRIMSON = "#c8102e"
CRIMSON_SOFT = "#e23b52"
HIDDEN = "#ff2d46"


def _node(x: float, y: float, r: float, fill: str, stroke: str, op: float = 1.0) -> str:
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.4" opacity="{op:.2f}"/>'
    )


def _path(points: list[tuple[float, float]], stroke: str, width: float,
          op: float = 1.0, dash: str = "") -> str:
    d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}" '
        f'stroke-linecap="round" stroke-linejoin="round" opacity="{op:.2f}"'
        f'{dash_attr}/>'
    )


def build() -> str:
    rng = random.Random(SEED)
    parts: list[str] = []

    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">'
    )

    # -- defs: gradients and filters --
    parts.append("<defs>")
    parts.append(
        f'<radialGradient id="bg" cx="38%" cy="42%" r="85%">'
        f'<stop offset="0%" stop-color="{BG_1}"/>'
        f'<stop offset="100%" stop-color="{BG_0}"/></radialGradient>'
    )
    parts.append(
        f'<linearGradient id="crimson" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{CRIMSON_SOFT}"/>'
        f'<stop offset="100%" stop-color="{CRIMSON}"/></linearGradient>'
    )
    parts.append(
        '<filter id="glow" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="6" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        "</filter>"
    )
    parts.append(
        '<filter id="softglow" x="-60%" y="-60%" width="220%" height="220%">'
        '<feGaussianBlur stdDeviation="2.4" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
        "</filter>"
    )
    parts.append("</defs>")

    # -- background --
    parts.append(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')

    # subtle technical grid
    grid = []
    for gx in range(0, W + 1, 48):
        grid.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{H}"/>')
    for gy in range(0, H + 1, 48):
        grid.append(f'<line x1="0" y1="{gy}" x2="{W}" y2="{gy}"/>')
    parts.append(
        f'<g stroke="{GRID}" stroke-width="1" opacity="0.5">{"".join(grid)}</g>'
    )

    # -- faint ambient state nodes (background graph) --
    ambient = []
    for _ in range(26):
        x = rng.uniform(120, W - 120)
        y = rng.uniform(90, H - 90)
        r = rng.uniform(2.5, 5.0)
        ambient.append(_node(x, y, r, "#2a2f38", SILVER_DIM, op=0.5))
    parts.append(f'<g filter="url(#softglow)">{"".join(ambient)}</g>')

    # -- the security boundary: a vertical arc, fractured near the middle --
    bx = 980
    break_y0, break_y1 = 300, 400
    boundary = []
    boundary.append(_path([(bx, 70), (bx - 10, 180), (bx, break_y0)],
                          SILVER_DIM, 2.0, op=0.55, dash="2 7"))
    boundary.append(_path([(bx + 8, break_y1), (bx - 4, 560), (bx + 6, 650)],
                          SILVER_DIM, 2.0, op=0.55, dash="2 7"))
    # fracture shards around the break
    for _ in range(5):
        sx = bx + rng.uniform(-18, 22)
        sy = rng.uniform(break_y0 + 6, break_y1 - 6)
        ex = sx + rng.uniform(-26, 30)
        ey = sy + rng.uniform(-10, 10)
        boundary.append(_path([(sx, sy), (ex, ey)], CRIMSON, 1.4, op=0.7))
    parts.append(f'<g>{"".join(boundary)}</g>')

    # -- primary silver execution graph (left of boundary) --
    left_nodes = [
        (210, 360), (330, 250), (330, 470), (470, 180),
        (470, 360), (470, 540), (620, 300), (620, 470), (780, 360),
    ]
    edges = [
        (0, 1), (0, 2), (1, 3), (1, 4), (2, 4), (2, 5),
        (3, 6), (4, 6), (4, 7), (5, 7), (6, 8), (7, 8),
    ]
    graph = []
    for a, b in edges:
        graph.append(_path([left_nodes[a], left_nodes[b]], SILVER_DIM, 1.4, op=0.5))
    parts.append(f'<g>{"".join(graph)}</g>')
    silver_nodes = []
    for (x, y) in left_nodes:
        silver_nodes.append(_node(x, y, 7.5, "#161a20", SILVER, op=0.95))
    parts.append(f'<g filter="url(#softglow)">{"".join(silver_nodes)}</g>')

    # -- the crimson discovered path: threads graph, crosses the break --
    hidden = (1180, 350)
    crimson_path = [
        (210, 360), (330, 470), (470, 360), (620, 470),
        (780, 360), (bx, (break_y0 + break_y1) / 2), hidden,
    ]
    parts.append(
        f'<g filter="url(#glow)">'
        f'{_path(crimson_path, "url(#crimson)", 3.2, op=0.95)}'
        f"</g>"
    )
    # waypoint dots on the crimson path
    way = []
    for (x, y) in crimson_path[:-1]:
        way.append(_node(x, y, 4.0, CRIMSON, CRIMSON_SOFT, op=0.95))
    parts.append(f'<g filter="url(#softglow)">{"".join(way)}</g>')

    # -- the hidden / exposed node beyond the boundary --
    hx, hy = hidden
    parts.append(
        f'<g filter="url(#glow)">'
        f'<circle cx="{hx}" cy="{hy}" r="18" fill="none" '
        f'stroke="{HIDDEN}" stroke-width="2.2" opacity="0.6"/>'
        f'<circle cx="{hx}" cy="{hy}" r="10" fill="{HIDDEN}" opacity="0.95"/>'
        f"</g>"
    )

    # -- central emblem: angular sigma / forked-path glyph --
    ex, ey = 150, 150
    emblem = (
        f'<g transform="translate({ex},{ey})" filter="url(#softglow)">'
        f'<path d="M 0 -34 L 30 -34 L 10 -6 L 30 22 L 0 22 L -16 -6 Z" '
        f'fill="none" stroke="url(#crimson)" stroke-width="3.4" '
        f'stroke-linejoin="round"/>'
        f'<circle cx="0" cy="-34" r="4" fill="{SILVER}"/>'
        f'<circle cx="30" cy="22" r="4" fill="{HIDDEN}"/>'
        f"</g>"
    )
    parts.append(emblem)

    # -- wordmark + tagline --
    parts.append(
        f'<text x="210" y="150" fill="{SILVER}" font-size="64" '
        f'font-weight="700" letter-spacing="10">SHEGMA</text>'
    )
    parts.append(
        f'<text x="214" y="188" fill="{SILVER_DIM}" font-size="20" '
        f'font-weight="500" letter-spacing="4">STATEFUL SECURITY-INVARIANT TESTING</text>'
    )
    parts.append(
        f'<text x="214" y="640" fill="{CRIMSON_SOFT}" font-size="26" '
        f'font-weight="600" letter-spacing="2">Discover the Path. Expose the Flaw.</text>'
    )

    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    print(build())
