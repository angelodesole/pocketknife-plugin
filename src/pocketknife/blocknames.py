"""Dot colours and draw groups for ``pkBlockNames``. Pure Python."""

from __future__ import annotations

import colorsys
import hashlib

COLOR_MODES = ("Black", "ByDefinition")
SATURATION = 0.65
VALUE = 0.85

_BLACK = (0, 0, 0)
_WHITE = (255, 255, 255)

Rgb = tuple[int, int, int]


def definition_color(name: str) -> Rgb:
    """Returns a stable, random-looking colour for a block definition name.

    The hue comes from an MD5 hash of the name, so the same name gives the
    same colour in every session and file. Saturation and value are fixed.

    Args:
        name: Block definition name.

    Returns:
        ``(red, green, blue)``, each 0-255.
    """
    digest = hashlib.md5(name.encode("utf-8")).hexdigest()
    hue = int(digest[:8], 16) / 0x100000000
    red, green, blue = colorsys.hsv_to_rgb(hue, SATURATION, VALUE)
    return (round(red * 255), round(green * 255), round(blue * 255))


def _linear(channel: int) -> float:
    """Returns an sRGB channel (0-255) in linear light."""
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def text_color(background: Rgb) -> Rgb:
    """Returns black or white, whichever reads better on a background.

    Args:
        background: ``(red, green, blue)``, each 0-255.

    Returns:
        Black when the WCAG relative luminance is above 0.179, else white.
    """
    red, green, blue = (_linear(c) for c in background)
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return _BLACK if luminance > 0.179 else _WHITE


def dot_colors(name: str, mode: str) -> tuple[Rgb, Rgb]:
    """Returns the dot and text colours for a block definition.

    Args:
        name: Block definition name.
        mode: One of ``COLOR_MODES``.

    Returns:
        ``(dot, text)`` colours.
    """
    if mode == "ByDefinition":
        dot = definition_color(name)
        return dot, text_color(dot)
    return _BLACK, _WHITE


def group_points(
    points: list[tuple[float, float, float]], size: int = 32
) -> list[list[int]]:
    """Splits points into compact groups of at most ``size``.

    Each group is split in two at the median of its longest axis until it
    holds ``size`` points or fewer, so groups stay balanced however the
    points are spread. The display culls whole groups against the view, so
    it tests a few hundred boxes instead of thousands of points.

    Args:
        points: ``(x, y, z)`` coordinates.
        size: Largest group, at least 1.

    Returns:
        Lists of indices into ``points``; together they hold every index
        once. Empty when there are no points.
    """
    size = max(1, size)
    groups: list[list[int]] = []
    stack = [list(range(len(points)))] if points else []
    while stack:
        indices = stack.pop()
        if len(indices) <= size:
            groups.append(indices)
            continue
        spans = []
        for axis in range(3):
            values = [points[i][axis] for i in indices]
            spans.append(max(values) - min(values))
        axis = spans.index(max(spans))
        indices.sort(key=lambda i: points[i][axis])
        middle = len(indices) // 2
        stack.append(indices[middle:])
        stack.append(indices[:middle])
    return groups
