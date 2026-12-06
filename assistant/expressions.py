"""OLED expressions: the assistant's six faces, drawn as code.

Each expression is a function of a frame index (for animation) that
returns a set of drawing primitives on a 128x64 canvas. `render()`
rasterises the primitives into a boolean pixel grid -- the same grid is
what the SH1106 driver sends to the real OLED and what MockDisplay
shows as ASCII art in tests/demos.

The six faces: neutral, happy, thinking, speaking, surprised, sleepy.
"""
from __future__ import annotations

import math

WIDTH, HEIGHT = 128, 64

# A primitive is a tuple: ("circle", cx, cy, r, filled) |
# ("line", x0, y0, x1, y1) | ("arc_mouth", cx, cy, r, kind)
# kind in {"smile", "flat", "open", "o", "frown"}


def _eyes(kind: str, blink: bool) -> list[tuple]:
    lx, rx, ey = 38, 90, 26
    if blink or kind == "sleepy":
        return [("line", lx - 10, ey, lx + 10, ey),
                ("line", rx - 10, ey, rx + 10, ey)]
    if kind == "happy":
        # upward arcs approximated by short raised lines
        return [("line", lx - 10, ey + 3, lx, ey - 5),
                ("line", lx, ey - 5, lx + 10, ey + 3),
                ("line", rx - 10, ey + 3, rx, ey - 5),
                ("line", rx, ey - 5, rx + 10, ey + 3)]
    if kind == "thinking":
        # one eye looks up-sideways
        return [("circle", lx, ey, 6, True), ("circle", rx + 4, ey - 4, 6, True)]
    r = 8 if kind == "surprised" else 6
    return [("circle", lx, ey, r, True), ("circle", rx, ey, r, True)]


def expression_primitives(name: str, frame: int = 0) -> list[tuple]:
    blink = (frame % 40 == 39)  # occasional blink on ambient faces
    if name == "neutral":
        return _eyes("neutral", blink) + [("arc_mouth", 64, 44, 12, "flat")]
    if name == "happy":
        return _eyes("happy", False) + [("arc_mouth", 64, 40, 14, "smile")]
    if name == "thinking":
        dots = [("circle", 52 + 12 * i, 50, 2, True) for i in range(1 + (frame // 8) % 3)]
        return _eyes("thinking", False) + [("arc_mouth", 64, 46, 8, "flat")] + dots
    if name == "speaking":
        openness = [6, 11, 8, 12][frame % 4]  # mouth animates while talking
        return _eyes("neutral", False) + [("arc_mouth", 64, 44, openness, "open")]
    if name == "surprised":
        return _eyes("surprised", False) + [("arc_mouth", 64, 46, 6, "o")]
    if name == "sleepy":
        zzz = [("line", 96 + (frame // 6) % 3 * 2, 14, 104 + (frame // 6) % 3 * 2, 14),
               ("line", 104 + (frame // 6) % 3 * 2, 14, 96 + (frame // 6) % 3 * 2, 22),
               ("line", 96 + (frame // 6) % 3 * 2, 22, 104 + (frame // 6) % 3 * 2, 22)]
        return _eyes("sleepy", True) + [("arc_mouth", 64, 46, 7, "flat")] + zzz
    raise ValueError(f"Unknown expression: {name}")


EXPRESSIONS = ["neutral", "happy", "thinking", "speaking", "surprised", "sleepy"]


def _plot(grid, x, y):
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        grid[y][x] = True


def _line(grid, x0, y0, x1, y1):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        _plot(grid, round(x0 + (x1 - x0) * i / steps),
              round(y0 + (y1 - y0) * i / steps))


def _circle(grid, cx, cy, r, filled):
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d2 = dx * dx + dy * dy
            if (filled and d2 <= r * r) or (not filled and abs(d2 - r * r) <= r):
                _plot(grid, cx + dx, cy + dy)


def _mouth(grid, cx, cy, r, kind):
    if kind == "flat":
        _line(grid, cx - r, cy, cx + r, cy)
    elif kind == "smile":
        for a in range(15, 166):
            t = math.radians(a)
            _plot(grid, round(cx + r * math.cos(t)), round(cy + 0.6 * r * math.sin(t)))
    elif kind == "frown":
        for a in range(195, 346):
            t = math.radians(a)
            _plot(grid, round(cx + r * math.cos(t)), round(cy + 8 + 0.6 * r * math.sin(t)))
    elif kind in ("open", "o"):
        _circle(grid, cx, cy, r, kind == "o")


def render(name: str, frame: int = 0) -> list[list[bool]]:
    """Rasterise an expression to a 64x128 boolean grid (grid[y][x])."""
    grid = [[False] * WIDTH for _ in range(HEIGHT)]
    for prim in expression_primitives(name, frame):
        if prim[0] == "circle":
            _circle(grid, prim[1], prim[2], prim[3], prim[4])
        elif prim[0] == "line":
            _line(grid, prim[1], prim[2], prim[3], prim[4])
        elif prim[0] == "arc_mouth":
            _mouth(grid, prim[1], prim[2], prim[3], prim[4])
    return grid


def to_ascii(grid: list[list[bool]]) -> str:
    """Downsampled ASCII preview (2x4 pixels per char) for terminals."""
    lines = []
    for y in range(0, HEIGHT, 4):
        row = ""
        for x in range(0, WIDTH, 2):
            lit = any(grid[yy][xx] for yy in range(y, min(y + 4, HEIGHT))
                      for xx in range(x, min(x + 2, WIDTH)))
            row += "#" if lit else " "
        lines.append(row)
    return "\n".join(lines)
