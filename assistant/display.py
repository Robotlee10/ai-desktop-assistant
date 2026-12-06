"""Display backends: mock (tests/demos) and real SH1106 OLED.

The 1.3-inch OLED in the budget is a 128x64 SH1106 part (I2C, 0x3C) --
note it is NOT the SSD1306: it has a 2-pixel column offset and its own
driver (luma.oled's sh1106 device on the Pi).
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from . import expressions


class Display(ABC):
    @abstractmethod
    def show(self, expression_name: str, frame: int = 0) -> None:
        """Draw the named expression."""


class MockDisplay(Display):
    """Keeps the last rendered grid; tests assert on it, demos print it."""

    def __init__(self):
        self.grid: list[list[bool]] | None = None
        self.expression: str | None = None
        self.frames_shown = 0

    def show(self, expression_name: str, frame: int = 0) -> None:
        self.expression = expression_name
        self.grid = expressions.render(expression_name, frame)
        self.frames_shown += 1

    def ascii(self) -> str:
        return expressions.to_ascii(self.grid) if self.grid else ""


class SH1106Display(Display):  # pragma: no cover - hardware only
    def __init__(self, i2c_address: int = 0x3C):
        try:
            from luma.core.interface.serial import i2c
            from luma.oled.device import sh1106
            from PIL import Image, ImageDraw
        except ImportError as exc:
            raise RuntimeError(
                "SH1106 backend needs luma.oled + Pillow on the Pi") from exc
        self._device = sh1106(i2c(port=1, address=i2c_address))
        self._Image, self._Draw = Image, ImageDraw

    def show(self, expression_name: str, frame: int = 0) -> None:
        grid = expressions.render(expression_name, frame)
        img = self._Image.new("1", (expressions.WIDTH, expressions.HEIGHT))
        px = img.load()
        for y in range(expressions.HEIGHT):
            for x in range(expressions.WIDTH):
                if grid[y][x]:
                    px[x, y] = 1
        self._device.display(img)
