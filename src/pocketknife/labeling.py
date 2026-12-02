"""Spatial ordering and label text for ``pkAutoLabel``. Pure Python.

Every entity is reduced to one point (the centre of its bounding box). The
ordering functions return indices into the input list, in label order.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Point3 = tuple[float, float, float]

LINEAR = "Linear"
POLAR = "Polar"
_TAU = 2.0 * math.pi


@dataclass(frozen=True)
class OrderSpec:
    """How entities are ordered.

    Attributes:
        mode: ``"Linear"`` or ``"Polar"``.
        signs: +1 (ascending) or -1 (descending) for X, Y and Z. Polar uses
            only Z.
        first_axis: Linear only: ``"X"`` numbers along X inside rows (rows
            along Y); ``"Y"`` numbers along Y inside columns (columns along X).
        clockwise: Polar only: True for clockwise.
    """

    mode: str
    signs: tuple[int, int, int]
    first_axis: str
    clockwise: bool


def cluster(values: list[float], tol: float) -> list[list[int]]:
    """Groups values whose consecutive gaps are within a tolerance.

    Values are sorted ascending (ties keep input order) and a new group
    starts where the gap to the previous value exceeds ``tol``. The gap is
    measured to the previous value, not to the group's first, so a slow
    drift stays one group.

    Args:
        values: Values to group.
        tol: Largest gap inside a group.

    Returns:
        Groups of indices into ``values``, ascending.
    """
    indices = sorted(range(len(values)), key=lambda i: (values[i], i))
    groups: list[list[int]] = []
    previous = None
    for i in indices:
        if previous is None or values[i] - previous > tol:
            groups.append([])
        groups[-1].append(i)
        previous = values[i]
    return groups


def _levels(points: list[Point3], z_sign: int, tol: float) -> list[list[int]]:
    """Returns indices grouped in Z levels, in level order."""
    return cluster([z_sign * p[2] for p in points], tol)


def linear_order(
    points: list[Point3],
    signs: tuple[int, int, int],
    first_axis: str,
    tol: float,
) -> list[int]:
    """Orders points by levels (Z), rows or columns, then along the row.

    Args:
        points: ``(x, y, z)`` points.
        signs: +1 or -1 for X, Y and Z.
        first_axis: ``"X"``: along X inside rows, rows along Y. ``"Y"``:
            along Y inside columns, columns along X.
        tol: Largest gap inside a level or a row.

    Returns:
        Indices into ``points`` in label order.
    """
    along = 0 if first_axis == "X" else 1
    across = 1 - along
    result = []
    for level in _levels(points, signs[2], tol):
        rows = cluster([signs[across] * points[i][across] for i in level], tol)
        for row in rows:
            members = [level[k] for k in row]
            members.sort(key=lambda i: (signs[along] * points[i][along], i))
            result.extend(members)
    return result


def _polar_level(
    points: list[Point3],
    level: list[int],
    center: tuple[float, float],
    start: float,
    clockwise: bool,
    tol: float,
) -> list[int]:
    """Orders the points of one level around a centre."""
    at_centre = []
    keyed = []
    for i in level:
        dx = points[i][0] - center[0]
        dy = points[i][1] - center[1]
        radius = math.hypot(dx, dy)
        if radius < tol:
            at_centre.append(i)
            continue
        angle = math.atan2(dy, dx)
        rel = (start - angle) % _TAU if clockwise else (angle - start) % _TAU
        if _TAU - rel < tol / radius:
            rel = 0.0
        keyed.append((rel, radius, i))
    keyed.sort()
    result = sorted(at_centre)
    ray: list[tuple[float, int]] = []
    previous = None
    for rel, radius, i in keyed:
        if previous is not None and rel - previous[0] >= tol / max(previous[1], radius):
            result.extend(i for _, i in sorted(ray))
            ray = []
        ray.append((radius, i))
        previous = (rel, radius)
    result.extend(i for _, i in sorted(ray))
    return result


def polar_order(
    points: list[Point3],
    center: tuple[float, float],
    start: float,
    clockwise: bool,
    z_sign: int,
    tol: float,
) -> list[int]:
    """Orders points by Z levels, then around a centre in plan.

    Points within ``tol`` of the centre come first in their level. Points on
    the same ray (angular gap below ``tol / radius``) go inner first.

    Args:
        points: ``(x, y, z)`` points.
        center: ``(x, y)`` of the centre.
        start: Start direction, radians from +X, counterclockwise.
        clockwise: True to turn clockwise.
        z_sign: +1 for ascending levels, -1 for descending.
        tol: Level tolerance and distance tolerance on rays.

    Returns:
        Indices into ``points`` in label order.
    """
    result = []
    for level in _levels(points, z_sign, tol):
        result.extend(_polar_level(points, level, center, start, clockwise, tol))
    return result


def start_angle(
    points: list[Point3],
    center: tuple[float, float],
    start_point: Point3 | None,
    tol: float,
) -> float | None:
    """Returns the polar start direction.

    Args:
        points: ``(x, y, z)`` points.
        center: ``(x, y)`` of the centre.
        start_point: A picked point, or None to start from the point nearest
            to the world origin.
        tol: Distance below which a point counts as on the centre.

    Returns:
        Radians from +X. None when ``start_point`` is on the centre. With no
        ``start_point``, 0 when the nearest point is on the centre or there
        are no points.
    """
    if start_point is not None:
        dx = start_point[0] - center[0]
        dy = start_point[1] - center[1]
        if math.hypot(dx, dy) < tol:
            return None
        return math.atan2(dy, dx)
    if not points:
        return 0.0
    nearest = min(
        range(len(points)),
        key=lambda i: (sum(c * c for c in points[i]), i),
    )
    dx = points[nearest][0] - center[0]
    dy = points[nearest][1] - center[1]
    if math.hypot(dx, dy) < tol:
        return 0.0
    return math.atan2(dy, dx)


def bbox_center(points: list[Point3]) -> Point3:
    """Returns the centre of the bounding box of points (origin if none)."""
    if not points:
        return (0.0, 0.0, 0.0)
    return tuple(
        (min(p[k] for p in points) + max(p[k] for p in points)) / 2.0 for k in range(3)
    )


def order(
    points: list[Point3],
    spec: OrderSpec,
    tol: float,
    center: tuple[float, float] | None = None,
    start_point: Point3 | None = None,
) -> list[int]:
    """Orders points as ``spec`` says.

    Args:
        points: ``(x, y, z)`` points.
        spec: The order.
        tol: Row, level and ray tolerance.
        center: Polar centre; None for the centre of the points' box.
        start_point: Polar start point; None, or a point on the centre, to
            start from the point nearest to the world origin.

    Returns:
        Indices into ``points`` in label order.
    """
    if spec.mode == LINEAR:
        return linear_order(points, spec.signs, spec.first_axis, tol)
    if center is None:
        box = bbox_center(points)
        center = (box[0], box[1])
    start = start_angle(points, center, start_point, tol)
    if start is None:
        start = start_angle(points, center, None, tol)
    return polar_order(points, center, start, spec.clockwise, spec.signs[2], tol)


def _signed_axis(token: str) -> tuple[str, int]:
    """Splits ``"-X"`` into ``("X", -1)``."""
    if token.startswith("-"):
        return token[1:].strip(), -1
    return token, 1


def parse_order(text: str) -> OrderSpec:
    """Parses an order written as text (Grasshopper input).

    Linear: three axes, X and Y in either order then Z, each with an optional
    ``-`` (``"X,Y,Z"``, ``"-Y,X,-Z"``). Polar: ``CW`` or ``CCW`` then ``Z`` or
    ``-Z``. Case and spaces are ignored.

    Args:
        text: The order.

    Returns:
        The parsed order.

    Raises:
        ValueError: If the text is not a valid order.
    """
    tokens = [t.strip().upper() for t in (text or "").split(",")]
    if len(tokens) == 2 and tokens[0] in ("CW", "CCW"):
        axis, sign = _signed_axis(tokens[1])
        if axis == "Z":
            return OrderSpec(POLAR, (1, 1, sign), "X", tokens[0] == "CW")
    if len(tokens) == 3:
        parsed = [_signed_axis(t) for t in tokens]
        axes = [axis for axis, _ in parsed]
        if axes in (["X", "Y", "Z"], ["Y", "X", "Z"]):
            signs = {axis: sign for axis, sign in parsed}
            return OrderSpec(
                LINEAR, (signs["X"], signs["Y"], signs["Z"]), axes[0], True
            )
    raise ValueError(f"Invalid order {text!r}: use e.g. 'X,Y,Z', '-Y,X,Z', 'CW,Z'.")


def format_label(number: int, prefix: str, suffix: str, digits: int) -> str:
    """Returns ``prefix + number + suffix``, the number zero-padded.

    Args:
        number: The number.
        prefix: Text before the number.
        suffix: Text after the number.
        digits: Minimum number of digits; longer numbers are not cut.

    Returns:
        The label.
    """
    return f"{prefix}{str(number).zfill(digits)}{suffix}"


def labels_for(
    ranks: list[int], start: int, prefix: str, suffix: str, digits: int
) -> list[str]:
    """Returns the labels in input order.

    Args:
        ranks: Input indices in label order (as returned by ``order``).
        start: Number of the first label.
        prefix: Text before the number.
        suffix: Text after the number.
        digits: Minimum number of digits.

    Returns:
        One label per input item, in input order.
    """
    labels = [""] * len(ranks)
    for position, index in enumerate(ranks):
        labels[index] = format_label(start + position, prefix, suffix, digits)
    return labels


def label_slots(
    points: list[Point3 | None],
    spec: OrderSpec,
    tol: float,
    center: tuple[float, float] | None,
    start_point: Point3 | None,
    start: int,
    prefix: str,
    suffix: str,
    digits: int,
) -> tuple[list[str | None], list[int | None]]:
    """Labels and ranks with one slot per input, None where there is no point.

    Empty slots are skipped by the numbering but keep their place, so the
    outputs stay aligned with the input (Grasshopper branches).

    Args:
        points: ``(x, y, z)`` per slot, or None for an empty slot.
        spec: The order.
        tol: Row, level and ray tolerance.
        center: Polar centre, or None.
        start_point: Polar start point, or None.
        start: Number of the first label.
        prefix: Text before the number.
        suffix: Text after the number.
        digits: Minimum number of digits.

    Returns:
        ``(labels, ranks)``: per slot, the label and the 0-based position in
        the numbering, both None for empty slots.
    """
    slots = [i for i, point in enumerate(points) if point is not None]
    ranks = order([points[i] for i in slots], spec, tol, center, start_point)
    labels: list[str | None] = [None] * len(points)
    positions: list[int | None] = [None] * len(points)
    for position, index in enumerate(ranks):
        slot = slots[index]
        labels[slot] = format_label(start + position, prefix, suffix, digits)
        positions[slot] = position
    return labels, positions
