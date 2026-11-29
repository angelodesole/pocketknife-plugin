"""Pure-Python rebuild of faceted curves into lines, arcs and minimal NURBS.

Exporters (Revit, SketchUp, Blender) write circles, arcs and free curves as
polylines. This module finds true corners, recognises the runs that are
exactly lines or uniformly faceted arcs, and fits the rest with cubic
B-splines of minimum control-point count, keeping every input vertex within
tolerance. No Rhino and no numpy dependency.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import NamedTuple

from pocketknife.geometry3d import principal_axes

Vec3 = tuple[float, float, float]

RHYTHM_EXCESS = math.radians(5.0)
RHYTHM_RATIO = 2.0


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Vec3) -> Vec3:
    n = _norm(a)
    return (0.0, 0.0, 0.0) if n == 0.0 else _scale(a, 1.0 / n)


def _dist(a: Vec3, b: Vec3) -> float:
    return _norm(_sub(a, b))


def _angle(a: Vec3, b: Vec3) -> float:
    """Angle between two vectors, in radians."""
    na, nb = _norm(a), _norm(b)
    if na == 0.0 or nb == 0.0:
        return 0.0
    c = _dot(a, b) / (na * nb)
    return math.acos(max(-1.0, min(1.0, c)))


def dedupe(points: Sequence[Vec3], closed: bool, eps: float) -> list[Vec3]:
    """Removes consecutive duplicate vertices.

    Args:
        points: Vertices.
        closed: True for a closed ring; a last vertex equal to the first is
            removed too.
        eps: Vertices closer than this are duplicates.

    Returns:
        The cleaned vertices.
    """
    out: list[Vec3] = []
    for p in points:
        p = (float(p[0]), float(p[1]), float(p[2]))
        if not out or _dist(p, out[-1]) > eps:
            out.append(p)
    if closed:
        while len(out) > 1 and _dist(out[0], out[-1]) <= eps:
            out.pop()
    return out


def turning_angles(points: Sequence[Vec3], closed: bool) -> list[float]:
    """Turning angle at every vertex.

    Args:
        points: Vertices without duplicates.
        closed: True for a closed ring.

    Returns:
        Angles in radians; the ends of an open polyline get 0.
    """
    n = len(points)
    out = [0.0] * n
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            continue
        prev, nxt = points[(i - 1) % n], points[(i + 1) % n]
        out[i] = _angle(_sub(points[i], prev), _sub(nxt, points[i]))
    return out


def find_corners(
    points: Sequence[Vec3], closed: bool, corner_angle: float
) -> list[int]:
    """Finds the true corners of a faceted polyline.

    A vertex is a corner if it turns at least ``corner_angle``, or if it
    breaks the rhythm of the facets around it: it turns at least 5 degrees
    more than, and at least twice as much as, its neighbours.

    Args:
        points: Vertices without duplicates.
        closed: True for a closed ring.
        corner_angle: Corner angle in radians.

    Returns:
        Sorted corner indices; an open polyline always has its two ends.
    """
    n = len(points)
    angles = turning_angles(points, closed)
    corners = []
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            corners.append(i)
            continue
        a = angles[i]
        if not closed and i == 1:
            m = angles[2] if n > 3 else 0.0
        elif not closed and i == n - 2:
            m = angles[n - 3] if n > 3 else 0.0
        else:
            m = max(angles[(i - 1) % n], angles[(i + 1) % n])
        if a >= corner_angle - 1e-9 or (
            a - m >= RHYTHM_EXCESS and a >= RHYTHM_RATIO * m
        ):
            corners.append(i)
    return corners


PRIMITIVE_FIT = 0.1
LINE_TURN = 1e-6  # radians: exported collinear vertices are exact
ARC_END_BREAK = 0.25
LINE_MIN_EDGES = 3
ARC_MIN_VERTICES = 4
ARC_MIN_SWEEP = math.radians(20.0)
REGULARITY = 0.02


class Run(NamedTuple):
    """A run of vertices that becomes one output piece.

    Attributes:
        kind: ``"line"``, ``"arc"``, ``"circle"`` or ``"free"``.
        start: Index of the first vertex.
        end: Index of the last vertex (cyclic on rings: may be < start; for a
            circle it equals ``start``).
        center: Circle centre (arcs and circles).
        normal: Circle plane normal (arcs and circles).
        radius: Circle radius (arcs and circles).
    """

    kind: str
    start: int
    end: int
    center: Vec3 | None = None
    normal: Vec3 | None = None
    radius: float | None = None


def solve(matrix: list[list[float]], rhs: list[float]) -> list[float] | None:
    """Solves a dense linear system by Gaussian elimination with pivoting.

    Args:
        matrix: Square matrix (copied, not modified).
        rhs: Right-hand side.

    Returns:
        The solution, or None if the matrix is singular.
    """
    n = len(rhs)
    a = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-14:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        inv = 1.0 / a[col][col]
        for r in range(col + 1, n):
            f = a[r][col] * inv
            if f != 0.0:
                row_r, row_c = a[r], a[col]
                for c in range(col, n + 1):
                    row_r[c] -= f * row_c[c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = a[r][n] - sum(a[r][c] * x[c] for c in range(r + 1, n))
        x[r] = s / a[r][r]
    return x


def solve_banded(band: list[list[float]], rhs: list[float]) -> list[float] | None:
    """Solves a symmetric positive definite banded system by Cholesky.

    Args:
        band: Upper band of the matrix: ``band[i][d]`` is entry
            ``(i, i + d)``, every row as long as the half bandwidth plus one
            (entries past the last column are ignored). Not modified.
        rhs: Right-hand side.

    Returns:
        The solution, or None if the matrix is not numerically positive
        definite (the caller may then try ``solve``).
    """
    n = len(rhs)
    if n == 0:
        return []
    width = len(band[0]) - 1
    r = [row[:] for row in band]
    for k in range(n):
        rk = r[k]
        pivot = rk[0]
        if not pivot > 1e-12 * max(abs(band[k][0]), 1e-300):
            return None
        pivot = math.sqrt(pivot)
        inv = 1.0 / pivot
        rk[0] = pivot
        last = min(width, n - 1 - k)
        for d in range(1, last + 1):
            rk[d] *= inv
        for d in range(1, last + 1):
            ud = rk[d]
            if ud == 0.0:
                continue
            rj = r[k + d]
            for e in range(d, last + 1):
                rj[e - d] -= ud * rk[e]
    y = list(rhs)
    for k in range(n):
        rk = r[k]
        y[k] /= rk[0]
        yk = y[k]
        if yk != 0.0:
            for d in range(1, min(width, n - 1 - k) + 1):
                y[k + d] -= rk[d] * yk
    x = [0.0] * n
    for k in range(n - 1, -1, -1):
        rk = r[k]
        s = y[k]
        for d in range(1, min(width, n - 1 - k) + 1):
            s -= rk[d] * x[k + d]
        x[k] = s / rk[0]
    return x


def best_plane(points: Sequence[Vec3]) -> tuple[Vec3, Vec3, float]:
    """Best-fit plane of a point set.

    Args:
        points: At least three points.

    Returns:
        ``(centroid, unit normal, max distance of the points from the plane)``.
    """
    n = len(points)
    c = (
        sum(p[0] for p in points) / n,
        sum(p[1] for p in points) / n,
        sum(p[2] for p in points) / n,
    )
    axes = principal_axes(points)

    def spread(axis: Vec3) -> float:
        return sum(_dot(_sub(p, c), axis) ** 2 for p in points)

    normal = min(axes, key=spread)
    return c, normal, max(abs(_dot(_sub(p, c), normal)) for p in points)


def _frame(normal: Vec3) -> tuple[Vec3, Vec3]:
    helper = (1.0, 0.0, 0.0) if abs(normal[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit(_cross(normal, helper))
    return u, _cross(normal, u)


def fit_circle(points: Sequence[Vec3], normal: Vec3) -> tuple[Vec3, float]:
    """Least-squares (Kasa) circle of points in the plane of ``normal``.

    Args:
        points: Points, roughly coplanar.
        normal: Plane normal.

    Returns:
        ``(center, radius)``; the centre lies in the points' mean plane.
    """
    origin = points[0]
    u, v = _frame(normal)
    xy = [(_dot(_sub(p, origin), u), _dot(_sub(p, origin), v)) for p in points]
    ata = [[0.0] * 3 for _ in range(3)]
    atb = [0.0] * 3
    for x, y in xy:
        row = (x, y, 1.0)
        rhs = -(x * x + y * y)
        for i in range(3):
            atb[i] += row[i] * rhs
            for j in range(3):
                ata[i][j] += row[i] * row[j]
    sol = solve(ata, atb)
    if sol is None:
        return origin, math.inf
    d, e, f = sol
    cx, cy = -d / 2.0, -e / 2.0
    r = math.sqrt(max(cx * cx + cy * cy - f, 0.0))
    mean_h = sum(_dot(_sub(p, origin), normal) for p in points) / len(points)
    center = _add(
        origin, _add(_add(_scale(u, cx), _scale(v, cy)), _scale(normal, mean_h))
    )
    return center, r


def _point_segment_distance(p: Vec3, a: Vec3, b: Vec3) -> float:
    ab = _sub(b, a)
    length_sq = _dot(ab, ab)
    if length_sq == 0.0:
        return _dist(p, a)
    t = max(0.0, min(1.0, _dot(_sub(p, a), ab) / length_sq))
    return _dist(p, _add(a, _scale(ab, t)))


def _within(values: Sequence[float], ratio: float) -> bool:
    if len(values) < 2:
        return True
    mean = sum(values) / len(values)
    return all(abs(v - mean) <= ratio * abs(mean) for v in values)


def _is_line(pts: Sequence[Vec3], turns: Sequence[float], tol: float) -> bool:
    if len(pts) < LINE_MIN_EDGES + 1:
        return False
    if any(t > LINE_TURN for t in turns[1:-1]):
        return False
    a, b = pts[0], pts[-1]
    return all(_point_segment_distance(p, a, b) <= PRIMITIVE_FIT * tol for p in pts)


def _same_side(pts: Sequence[Vec3], normal: Vec3) -> bool:
    signs = set()
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        s = _dot(_cross(_sub(b, a), _sub(c, b)), normal)
        if abs(s) > 1e-15:
            signs.add(s > 0)
    return len(signs) <= 1


def _sweep(pts: Sequence[Vec3], center: Vec3) -> float:
    return sum(_angle(_sub(a, center), _sub(b, center)) for a, b in zip(pts, pts[1:]))


def _arc_fit(
    pts: Sequence[Vec3], turns: Sequence[float], tol: float, closed: bool
) -> tuple[Vec3, Vec3, float] | None:
    """Circle of an arc run, or None if the run is not a faceted arc.

    ``turns`` are the turning angles at ``pts`` (the ends' values unused).
    For an open run the centre is taken on the perpendicular bisector of
    the ends, so the arc passes through both end vertices.
    """
    if len(pts) < ARC_MIN_VERTICES:
        return None
    limit = PRIMITIVE_FIT * tol
    edges = [_dist(a, b) for a, b in zip(pts, pts[1:])]
    inner_turns = list(turns) if closed else list(turns[1:-1])
    if not _within(edges, REGULARITY) or not _within(inner_turns, REGULARITY):
        return None
    _, normal, flat = best_plane(pts)
    if flat > limit or not _same_side(pts, normal):
        return None
    center, radius = fit_circle(pts, normal)
    if not closed:
        a, b = pts[0], pts[-1]
        mid = _scale(_add(a, b), 0.5)
        axis = _unit(_cross(normal, _sub(b, a)))
        center = _add(mid, _scale(axis, _dot(_sub(center, mid), axis)))
        radius = _dist(center, a)
    if not math.isfinite(radius):
        return None
    if any(abs(_dist(p, center) - radius) > limit for p in pts):
        return None
    return center, normal, radius


def partition(
    points: Sequence[Vec3], closed: bool, tol: float, corners: Sequence[int]
) -> list[Run]:
    """Splits a polyline into line, arc, circle and free runs.

    Args:
        points: Vertices without duplicates.
        closed: True for a closed ring.
        tol: Tolerance at the vertices.
        corners: Corner indices from ``find_corners``.

    Returns:
        Runs in order, covering every edge exactly once.
    """
    n = len(points)
    turns = turning_angles(points, closed)
    if closed and not corners:
        fit = _arc_fit(points, turns, tol, True)
        if fit is not None and _sweep(list(points) + [points[0]], fit[0]) > math.pi:
            center, normal, radius = fit
            # Orient the normal by the traversal, so the circle runs the same way.
            winding = sum(
                _dot(_cross(_sub(a, center), _sub(b, center)), normal)
                for a, b in zip(points, list(points[1:]) + [points[0]])
            )
            if winding < 0:
                normal = _scale(normal, -1.0)
            return [Run("circle", 0, 0, center, normal, radius)]
        start = max(
            range(n), key=lambda i: (round(abs(turns[i] - turns[i - 1]), 9), -i)
        )

        def from_start(s0: int) -> list[Run]:
            ring = [(s0 + k) % n for k in range(n + 1)]
            return _partition_stretch(points, turns, ring, tol, cyclic=True)

        def score(runs: list[Run]) -> tuple[int, int]:
            free = sum((r.end - r.start) % n or n for r in runs if r.kind == "free")
            return (free, len(runs))

        # The seam may fall inside a primitive: retry from each run boundary
        # and keep the partition with the fewest free edges, then runs.
        best = from_start(start)
        for candidate in [r.start for r in best][:12]:
            runs = from_start(candidate)
            if score(runs) < score(best):
                best = runs
        return best
    elif closed:
        cs = sorted(corners)
        stretches = []
        for a, b in zip(cs, cs[1:] + [cs[0] + n]):
            stretches.append([k % n for k in range(a, b + 1)])
    else:
        cs = sorted(corners)
        stretches = [list(range(a, b + 1)) for a, b in zip(cs, cs[1:])]
    runs: list[Run] = []
    for idx in stretches:
        runs += _partition_stretch(points, turns, idx, tol)
    return runs


def _arc_ends_clean(
    points: Sequence[Vec3],
    turns: Sequence[float],
    idx: list[int],
    p: int,
    q: int,
    cyclic: bool,
) -> bool:
    """True if an arc run ends where the facet rhythm really changes.

    A faceted arc from an exporter stops where a line, a corner or another
    arc begins: the turn or the edge length beyond its ends changes sharply.
    A run that only stops because a smooth curve drifted out of regularity
    is part of a free curve, not an arc.
    """
    last = len(idx) - 1
    inner = [turns[i] for i in idx[p + 1 : q]]
    facet_turn = sum(inner) / len(inner)
    edges = [_dist(points[a], points[b]) for a, b in zip(idx[p:q], idx[p + 1 : q + 1])]
    facet_edge = sum(edges) / len(edges)

    def broken(at: int, beyond: int | None) -> bool:
        if beyond is None:
            return True
        turn_change = abs(turns[idx[at]] - facet_turn) >= ARC_END_BREAK * facet_turn
        edge = _dist(points[idx[at]], points[beyond])
        edge_change = abs(edge - facet_edge) >= ARC_END_BREAK * facet_edge
        return turn_change or edge_change

    before = idx[p - 1] if p > 0 else (idx[last - 1] if cyclic else None)
    after = idx[q + 1] if q < last else (idx[1] if cyclic else None)
    return broken(p, before) and broken(q, after)


def _partition_stretch(
    points: Sequence[Vec3],
    turns: Sequence[float],
    idx: list[int],
    tol: float,
    cyclic: bool = False,
) -> list[Run]:
    out: list[Run] = []
    free_start = None
    p = 0
    last = len(idx) - 1

    def flush(end: int) -> None:
        nonlocal free_start
        if free_start is not None and end > free_start:
            pts = [points[i] for i in idx[free_start : end + 1]]
            straight = all(
                _point_segment_distance(q, pts[0], pts[-1]) <= PRIMITIVE_FIT * tol
                for q in pts
            )
            kind = "line" if end - free_start == 1 or straight else "free"
            out.append(Run(kind, idx[free_start], idx[end]))
        free_start = None

    while p < last:
        best_line = None
        q = p + LINE_MIN_EDGES
        while q <= last:
            sub = [points[i] for i in idx[p : q + 1]]
            if not _is_line(sub, [turns[i] for i in idx[p : q + 1]], tol):
                break
            best_line = q
            q += 1
        best_arc, arc_fit = None, None
        q = p + ARC_MIN_VERTICES - 1
        while q <= last:
            sub = [points[i] for i in idx[p : q + 1]]
            fit = _arc_fit(sub, [turns[i] for i in idx[p : q + 1]], tol, False)
            if fit is None:
                break
            if _sweep(sub, fit[0]) >= ARC_MIN_SWEEP:
                best_arc, arc_fit = q, fit
            q += 1
        if best_arc is not None and not _arc_ends_clean(
            points, turns, idx, p, best_arc, cyclic
        ):
            best_arc, arc_fit = None, None
        if best_line is None and best_arc is None:
            if free_start is None:
                free_start = p
            p += 1
            continue
        flush(p)
        if best_arc is not None and (best_line is None or best_arc > best_line):
            out.append(Run("arc", idx[p], idx[best_arc], *arc_fit))
            p = best_arc
        else:
            out.append(Run("line", idx[p], idx[best_line]))
            p = best_line
    flush(last)
    return out


# B-spline fitting ------------------------------------------------------------


def centripetal_params(points: Sequence[Vec3]) -> list[float]:
    """Centripetal parameters of points, from 0 to 1.

    Args:
        points: At least two distinct points.

    Returns:
        One parameter per point.
    """
    steps = [math.sqrt(_dist(a, b)) for a, b in zip(points, points[1:])]
    total = sum(steps) or 1.0
    out, acc = [0.0], 0.0
    for s in steps:
        acc += s
        out.append(acc / total)
    out[-1] = 1.0
    return out


def averaged_knots(params: Sequence[float], count: int, degree: int) -> list[float]:
    """Clamped knot vector for a least-squares fit (Piegl-Tiller 9.68-9.69).

    Args:
        params: Parameters of the fitted points.
        count: Number of control points.
        degree: Curve degree.

    Returns:
        The full knot vector, ``count + degree + 1`` values.
    """
    m = len(params)
    inner = []
    d = m / (count - degree)
    for j in range(1, count - degree):
        i = int(j * d)
        a = j * d - i
        inner.append((1.0 - a) * params[i - 1] + a * params[i])
    return [0.0] * (degree + 1) + inner + [1.0] * (degree + 1)


def _span(degree: int, knots: Sequence[float], count: int, u: float) -> int:
    if u >= knots[count]:
        return count - 1
    lo, hi = degree, count
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if u < knots[mid]:
            hi = mid
        else:
            lo = mid
    return lo


def _basis(degree: int, knots: Sequence[float], span: int, u: float) -> list[float]:
    """Non-zero basis functions at ``u`` (Piegl-Tiller A2.2)."""
    n = [1.0] + [0.0] * degree
    left = [0.0] * (degree + 1)
    right = [0.0] * (degree + 1)
    for j in range(1, degree + 1):
        left[j] = u - knots[span + 1 - j]
        right[j] = knots[span + j] - u
        saved = 0.0
        for r in range(j):
            denom = right[r + 1] + left[j - r]
            temp = n[r] / denom if denom != 0.0 else 0.0
            n[r] = saved + right[r + 1] * temp
            saved = left[j - r] * temp
        n[j] = saved
    return n


def bspline_point(
    degree: int, ctrl: Sequence[Vec3], knots: Sequence[float], u: float
) -> Vec3:
    """Point of a non-rational B-spline.

    Args:
        degree: Degree.
        ctrl: Control points.
        knots: Full clamped knot vector.
        u: Parameter in [0, 1].

    Returns:
        The point.
    """
    span = _span(degree, knots, len(ctrl), u)
    basis = _basis(degree, knots, span, u)
    x = y = z = 0.0
    for k, b in enumerate(basis):
        p = ctrl[span - degree + k]
        x += b * p[0]
        y += b * p[1]
        z += b * p[2]
    return (x, y, z)


def _derivative(degree: int, ctrl: Sequence[Vec3], knots: Sequence[float]):
    """Derivative curve ``(degree - 1, ctrl, knots)`` of a B-spline."""
    if degree == 0:
        return 0, [(0.0, 0.0, 0.0)], [0.0, 1.0]
    dctrl = []
    for i in range(len(ctrl) - 1):
        span = knots[i + degree + 1] - knots[i + 1]
        f = degree / span if span > 0.0 else 0.0
        dctrl.append(_scale(_sub(ctrl[i + 1], ctrl[i]), f))
    return degree - 1, dctrl, list(knots[1:-1])


def _project(
    points: Sequence[Vec3], curve, params: Sequence[float], steps: int = 4
) -> tuple[list[float], float]:
    """Newton projection of points on a curve, starting from ``params``.

    Returns:
        ``(parameters of the closest points, largest distance)``.
    """
    out, dists = _project_each(points, curve, params, steps)
    return out, max(dists, default=0.0)


def _project_each(
    points: Sequence[Vec3], curve, params: Sequence[float], steps: int = 4
) -> tuple[list[float], list[float]]:
    """``_project`` that returns the distance of every point.

    Returns:
        ``(parameters of the closest points, their distances)``.
    """
    degree, ctrl, knots = curve
    d1 = _derivative(degree, ctrl, knots)
    d2 = _derivative(*d1) if d1[0] > 0 else (0, [(0.0, 0.0, 0.0)], [0.0, 1.0])
    if degree >= 2:

        def evaluate(t):
            return _point_ders(degree, ctrl, d1[1], d2[1], knots, t)

    else:

        def evaluate(t):
            return (
                bspline_point(degree, ctrl, knots, t),
                bspline_point(*d1, t),
                (0.0, 0.0, 0.0),
            )

    out, dists = [], []
    for q, u in zip(points, params):
        best_u = u
        c, c1, c2 = evaluate(u)
        best = _dist(c, q)
        t = u
        for _ in range(steps):
            diff = _sub(c, q)
            f = _dot(diff, c1)
            df = _dot(c1, c1) + _dot(diff, c2)
            if df <= 0.0:
                break
            t = min(1.0, max(0.0, t - f / df))
            c, c1, c2 = evaluate(t)
            d = _dist(c, q)
            if d < best:
                best, best_u = d, t
        out.append(best_u)
        dists.append(best)
    return out, dists


def _point_ders(degree, ctrl, ctrl1, ctrl2, knots, u):
    """Point, first and second derivative of a B-spline of degree >= 2.

    ``ctrl1`` and ``ctrl2`` are the control points of the derivative curves
    (``_derivative``). The bases of degree ``degree - 1`` and ``degree - 2``
    are the intermediate rows of the basis triangle at the same span.

    Returns:
        ``(point, first derivative, second derivative)``.
    """
    span = _span(degree, knots, len(ctrl), u)
    n = [1.0] + [0.0] * degree
    left = [0.0] * (degree + 1)
    right = [0.0] * (degree + 1)
    rows = {0: [1.0]}
    for j in range(1, degree + 1):
        left[j] = u - knots[span + 1 - j]
        right[j] = knots[span + j] - u
        saved = 0.0
        for r in range(j):
            denom = right[r + 1] + left[j - r]
            temp = n[r] / denom if denom != 0.0 else 0.0
            n[r] = saved + right[r + 1] * temp
            saved = left[j - r] * temp
        n[j] = saved
        if j >= degree - 2:
            rows[j] = n[: j + 1]
    first = span - degree
    out = []
    for j, pts in ((degree, ctrl), (degree - 1, ctrl1), (degree - 2, ctrl2)):
        x = y = z = 0.0
        for k, b in enumerate(rows[j]):
            p = pts[first + k]
            x += b * p[0]
            y += b * p[1]
            z += b * p[2]
        out.append((x, y, z))
    return out[0], out[1], out[2]


def max_deviation(
    points: Sequence[Vec3], degree: int, ctrl: Sequence[Vec3], knots: Sequence[float]
) -> float:
    """Largest distance from the points to the curve.

    Args:
        points: Points that were fitted.
        degree: Degree.
        ctrl: Control points.
        knots: Full clamped knot vector.

    Returns:
        The maximum distance.
    """
    curve = (degree, ctrl, knots)
    params = centripetal_params(points)
    # Start each projection from the best of a coarse sampling.
    samples = [k / 64 for k in range(65)]
    pts = [bspline_point(degree, ctrl, knots, u) for u in samples]
    starts = []
    for q, u in zip(points, params):
        k = min(range(65), key=lambda i: _dist(pts[i], q))
        starts.append(
            samples[k]
            if _dist(pts[k], q) < _dist(bspline_point(degree, ctrl, knots, u), q)
            else u
        )
    return _project(points, curve, starts)[1]


MAX_CORRECTIONS = 40


def fit_with(
    points: Sequence[Vec3],
    count: int,
    t_start: Vec3 | None,
    t_end: Vec3 | None,
    tol: float | None = None,
):
    """Least-squares B-spline with fixed ends and optional end tangents.

    Parameters are corrected by projecting the points on each fit (Hoschek)
    until the fit stops improving or, with ``tol``, is clearly in or out.

    Args:
        points: Points to fit (at least two).
        count: Number of control points.
        t_start: Unit tangent direction at the start, or None.
        t_end: Unit tangent direction at the end, or None.
        tol: Optional tolerance, used only to stop the correction early.

    Returns:
        ``(degree, ctrl, knots)``, or None if the system is singular.
    """
    return _fit_core(points, count, t_start, t_end, tol)[0]


def _fit_core(points, count, t_start, t_end, tol):
    """``fit_with`` that also returns the deviation of its best fit."""
    params = centripetal_params(points)
    count = max(2, count)
    degree = min(3, count - 1)
    knots = averaged_knots(params, count, degree)
    res = _correct(points, params, knots, degree, t_start, t_end, tol)
    if res is None:
        return None, math.inf
    best, best_params, _, best_dev = res
    if not _well_behaved(points, best_params, best, t_start, t_end, tol or 0.0):
        best_dev = math.inf
    return best, best_dev


def _correct(points, params, knots, degree, t_start, t_end, tol, steps=None):
    """Least-squares fit at fixed knots with Hoschek parameter correction.

    Parameters are corrected by projecting the points on each fit until the
    fit stops improving or, with ``tol``, is clearly in or out.

    Args:
        points: Points to fit.
        params: Starting parameters.
        knots: Full clamped knot vector.
        degree: Degree.
        t_start: Unit tangent direction at the start, or None.
        t_end: Unit tangent direction at the end, or None.
        tol: Optional tolerance, used only to stop early.
        steps: Most corrections (``MAX_CORRECTIONS`` by default).

    Returns:
        ``(fit, params, distances, worst)`` of the best fit, or None if the
        system is singular at once. ``params`` are the projections the
        distances were measured at, so ``worst`` bounds the true deviation.
    """
    steps = MAX_CORRECTIONS if steps is None else steps
    count = len(knots) - degree - 1
    best, previous = None, math.inf
    for it in range(steps + 1):
        fit = _solve_fit(points, params, knots, count, degree, t_start, t_end)
        if fit is None:
            return best
        params, dists = _project_each(points, fit, params, steps=1)
        dev = max(dists)
        if best is None or dev < best[3]:
            best = (fit, params, dists, dev)
        if tol is not None and dev <= 0.5 * tol:
            break
        rate = dev / previous if previous > 0.0 else 0.0
        if rate > 0.97:
            break
        if tol is not None and it >= 2:
            # Linear convergence: stop if even the remaining iterations at
            # this rate cannot bring the deviation within tolerance.
            if dev * rate ** (steps - it) > tol:
                break
        previous = dev
    return best


def _well_behaved(points, params, fit, t_start, t_end, tol) -> bool:
    """Rejects fits that loop or cusp between the vertices.

    End tangents must point forward (no negative ray coefficient), and the
    curve between consecutive vertices must stay close to their edge: within
    a quarter of the edge length, or the tolerance if larger.
    """
    return not _misbehaving(points, params, fit, t_start, t_end, tol, True)


def _misbehaving(points, params, fit, t_start, t_end, tol, first=False):
    """Parameters where a fit loops or cusps (see ``_well_behaved``).

    Args:
        points: Fitted points.
        params: Their parameters on the fit.
        fit: ``(degree, ctrl, knots)``.
        t_start: Imposed start tangent, or None.
        t_end: Imposed end tangent, or None.
        tol: Tolerance.
        first: Stop at the first problem.

    Returns:
        ``(u, ua, ub)`` for each faulty stretch: a faulty parameter and the
        parameters of the points around it (``u`` itself at the ends).
    """
    degree, ctrl, knots = fit
    bad = []
    if len(ctrl) >= 4:
        if t_start is not None and _dot(_sub(ctrl[1], ctrl[0]), t_start) < 0:
            bad.append((0.0, 0.0, 0.0))
            if first:
                return bad
        if t_end is not None and _dot(_sub(ctrl[-1], ctrl[-2]), t_end) < 0:
            bad.append((1.0, 1.0, 1.0))
            if first:
                return bad
    for (a, ua), (b, ub) in zip(zip(points, params), zip(points[1:], params[1:])):
        limit = max(tol, 0.25 * _dist(a, b))
        for f in (0.25, 0.5, 0.75):
            u = ua + f * (ub - ua)
            c = bspline_point(degree, ctrl, knots, u)
            if _point_segment_distance(c, a, b) > limit:
                bad.append((u, ua, ub))
                if first:
                    return bad
                break
    return bad


def _solve_fit(points, params, knots, count, degree, t_start, t_end):
    """One least-squares solve at fixed parameters and knots."""
    p0, pn = points[0], points[-1]
    use_tangents = count >= 4
    # Each control point is (constant, [(var, coeff_vector)]).
    var = 0
    layout = []
    for i in range(count):
        if i == 0:
            layout.append(("fixed", p0))
        elif i == count - 1:
            layout.append(("fixed", pn))
        elif i == 1 and use_tangents and t_start is not None:
            layout.append(("ray", p0, t_start, var))
            var += 1
        elif i == count - 2 and use_tangents and t_end is not None:
            layout.append(("ray", pn, _scale(t_end, -1.0), var))
            var += 1
        else:
            layout.append(("free", var))
            var += 3
    if var == 0:
        return degree, [p0, pn], knots
    # Per entry and coordinate: (constant, variable or -1, coefficient).
    # A control point takes at most one variable per coordinate, so the
    # variables of one row are distinct.
    coords = []
    for entry in layout:
        if entry[0] == "fixed":
            coords.append([(entry[1][c], -1, 0.0) for c in range(3)])
        elif entry[0] == "ray":
            coords.append([(entry[1][c], entry[3], entry[2][c]) for c in range(3)])
        else:
            coords.append([(0.0, entry[1] + c, 1.0) for c in range(3)])
    # The normal matrix is symmetric and banded: a row couples only the
    # variables of degree + 1 consecutive control points. Upper band storage:
    # band[i][d] is entry (i, i + d).
    width = 0
    for i in range(count):
        low = [v for _, v, _ in coords[i] if v >= 0]
        if not low:
            continue
        for j in range(i, min(count, i + degree + 1)):
            high = [v for _, v, _ in coords[j] if v >= 0]
            if high:
                width = max(width, max(high) - min(low))
    band = [[0.0] * (width + 1) for _ in range(var)]
    atb = [0.0] * var
    for q, u in zip(points, params):
        span = _span(degree, knots, count, u)
        basis = _basis(degree, knots, span, u)
        first = span - degree
        for c in range(3):
            items = []
            const = 0.0
            for k, b in enumerate(basis):
                if b == 0.0:
                    continue
                k0, v, f = coords[first + k][c]
                const += b * k0
                if v >= 0 and f != 0.0:
                    items.append((v, b * f))
            rhs = q[c] - const
            # Variables of a row increase with the control point index.
            for a, (i, ci) in enumerate(items):
                atb[i] += ci * rhs
                row = band[i]
                for j, cj in items[a:]:
                    row[j - i] += ci * cj
    # Tiny pull of each tangent length toward a third of the chord: it only
    # decides when the points leave the length undetermined (few vertices).
    guess = _dist(p0, pn) / 3.0
    weight = 1e-6 * max(1.0, float(len(points)))
    for entry in layout:
        if entry[0] == "ray":
            band[entry[3]][0] += weight
            atb[entry[3]] += weight * guess
    sol = solve_banded(band, atb)
    if sol is None:
        dense = [[0.0] * var for _ in range(var)]
        for i, row in enumerate(band):
            for d, value in enumerate(row):
                if i + d < var:
                    dense[i][i + d] = dense[i + d][i] = value
        sol = solve(dense, atb)
    if sol is None:
        return None
    ctrl = []
    for entry in layout:
        if entry[0] == "fixed":
            ctrl.append(entry[1])
        elif entry[0] == "ray":
            ctrl.append(_add(entry[1], _scale(entry[2], sol[entry[3]])))
        else:
            v = entry[1]
            ctrl.append((sol[v], sol[v + 1], sol[v + 2]))
    return degree, ctrl, knots


# Restart a round from centripetal parameters while the previous round was
# farther than this many tolerances: projections on a coarse fit are poor.
COLD_START_FACTOR = 10.0
# Knot removal: a trial whose first solve is farther than this many
# tolerances is dropped, the others get at most REMOVAL_CORRECTIONS steps.
REMOVAL_PRECHECK = 2.0
REMOVAL_CORRECTIONS = 6


def schoenberg_whitney(params: Sequence[float], knots: Sequence[float]) -> bool:
    """Whether a cubic least-squares fit at these parameters is well posed.

    Schoenberg-Whitney condition: each basis function must hold its own
    parameter inside its support (the ends of the clamped vector count
    for the first and last). Otherwise the normal matrix is singular.

    Args:
        params: Parameters of the fitted points.
        knots: Full clamped cubic knot vector.

    Returns:
        True when every basis function can be matched to its own point.
    """
    count = len(knots) - 4
    ts = sorted(params)
    j, m = 0, len(ts)
    for i in range(count):
        lo, hi = knots[i], knots[i + 4]
        while j < m and ts[j] <= lo and not (i == 0 and ts[j] == lo):
            j += 1
        if j == m or (ts[j] >= hi and not (i == count - 1 and ts[j] == hi)):
            return False
        j += 1
    return True


def _split_candidates(knots, k, params):
    """Split parameters for span ``k``, with points on both sides first.

    The midpoint comes first, then the median gap of the points in the
    span; either is used only when it leaves a point on each side.
    """
    lo, hi = knots[k], knots[k + 1]
    inside = sorted(u for u in params if lo <= u <= hi)
    out = []
    mid = 0.5 * (lo + hi)
    if any(u < mid for u in inside) and any(u > mid for u in inside):
        out.append(mid)
    if len(inside) >= 2:
        # The gap closest to the median that splits distinct parameters.
        half = len(inside) // 2
        for i in sorted(range(1, len(inside)), key=lambda i: abs(i - half)):
            if inside[i - 1] < inside[i]:
                c = 0.5 * (inside[i - 1] + inside[i])
                if lo < c < hi and c not in out:
                    out.append(c)
                break
    return out


def _fit_adaptive(points, tol, t_start, t_end):
    """Cubic fit within tol with few control points, by knot insertion.

    Starts from one cubic span and, round after round, splits every span
    holding a point beyond ``tol`` or a loop between two points, until the
    fit is within tolerance. A span is split at its parameter midpoint or,
    when that leaves no point on one side, at the median gap of its points;
    a loop in a span without points splits the spans of the points around
    it. Then drops the inner knots that are not needed.

    Args:
        points: Points to fit (at least four).
        tol: Tolerance at the points.
        t_start: Unit tangent direction imposed at the start, or None.
        t_end: Unit tangent direction imposed at the end, or None.

    Returns:
        ``(degree, ctrl, knots)`` within ``tol``, or None.
    """
    knots = [0.0] * 4 + [1.0] * 4
    start = centripetal_params(points)
    params, worst = start, math.inf
    while True:
        # Each round starts from the previous projections and, while the
        # previous fit was coarse or the warm solve is singular, also from
        # scratch; the better fit wins.
        res = None
        cold = worst > COLD_START_FACTOR * tol or params is start
        if cold:
            res = _correct(points, start, knots, 3, t_start, t_end, tol)
        if params is not start:
            warm = _correct(points, params, knots, 3, t_start, t_end, tol)
            if res is None or (warm is not None and warm[3] < res[3]):
                res = warm
        if res is None and not cold:
            res = _correct(points, start, knots, 3, t_start, t_end, tol)
        if res is None:
            return None
        fit, params, dists, worst = res
        count = len(knots) - 4
        # span -> (error, spans to split instead when it cannot be split)
        errors: dict[int, tuple[float, tuple[int, ...]]] = {}
        for u, d in zip(params, dists):
            if d > tol:
                k = _span(3, knots, count, u)
                errors[k] = (max(errors.get(k, (0.0, ()))[0], d), ())
        for u, ua, ub in _misbehaving(points, params, fit, t_start, t_end, tol):
            around = (_span(3, knots, count, ua), _span(3, knots, count, ub))
            errors[_span(3, knots, count, u)] = (math.inf, around)
        if not errors:
            break
        new = list(knots)
        done = set()
        for _, k, around in sorted(
            ((e, k, a) for k, (e, a) in errors.items()), reverse=True
        ):
            # The span itself, then the spans of the points around a loop,
            # then its neighbours.
            for span in (k,) + around + (k - 1, k + 1):
                if span in done or not 3 <= span < len(knots) - 4:
                    continue
                for c in _split_candidates(knots, span, params):
                    trial = sorted(new + [c])
                    if schoenberg_whitney(params, trial):
                        new = trial
                        done.add(span)
                        break
                if span in done:
                    break
        if len(new) == len(knots):
            return None
        knots = new
    return _remove_knots(points, tol, t_start, t_end, fit, params, dists)


# Knot removal refits only the control points within this many of the ones
# the removed knot touches; the rest of the curve stays as it is.
REMOVAL_WINDOW = 2
KEEP_KNOT = "keep"


def _remove_knots(points, tol, t_start, t_end, fit, params, dists):
    """Drops inner knots, least local error first, while the fit holds.

    Each trial refits locally (``_local_removal``), or the whole curve when
    it has too few control points for a window.

    Args:
        points: Fitted points.
        tol: Tolerance at the points.
        t_start: Imposed start tangent, or None.
        t_end: Imposed end tangent, or None.
        fit: ``(degree, ctrl, knots)`` within ``tol``.
        params: Parameters of the points on ``fit``.
        dists: Their distances to ``fit``.

    Returns:
        The fit with the fewest knots found, within ``tol``.
    """
    knots = fit[2]

    def local_error(i):
        lo, hi = knots[i - 1], knots[i + 1]
        return max((d for u, d in zip(params, dists) if lo <= u <= hi), default=0.0)

    order = [knots[i] for i in sorted(range(4, len(knots) - 4), key=local_error)]
    for value in order:
        r = fit[2].index(value)
        res = _local_removal(points, tol, t_start, t_end, fit, params, dists, r)
        if res is None:
            res = _global_removal(points, tol, t_start, t_end, fit, params, r)
        if res is not None and res != KEEP_KNOT:
            fit, params, dists = res
    return fit


def _global_removal(points, tol, t_start, t_end, fit, params, r):
    """Refits the whole curve without knot ``r``.

    Returns:
        ``(fit, params, dists)`` within ``tol`` and well behaved, or None.
    """
    trial = fit[2][:r] + fit[2][r + 1 :]
    res = _correct(points, params, trial, 3, t_start, t_end, tol, 0)
    if res is None or res[3] > REMOVAL_PRECHECK * tol:
        return None
    if res[3] > tol:
        # Go on from the first solve instead of repeating it.
        more = _correct(
            points, res[1], trial, 3, t_start, t_end, tol, REMOVAL_CORRECTIONS - 1
        )
        if more is not None and more[3] < res[3]:
            res = more
        if res[3] > tol:
            return None
    if not _well_behaved(points, res[1], res[0], t_start, t_end, tol):
        return None
    return res[0], res[1], res[2]


def _local_removal(points, tol, t_start, t_end, fit, params, dists, r):
    """Removes knot ``r`` refitting only the control points around it.

    Without knot ``r`` the basis functions away from it are unchanged, so
    the control points outside a window stay as they are, and so does the
    curve beyond the support of the window: the points there keep their
    parameters and distances. The window is fitted to the points inside,
    with Hoschek correction.

    Returns:
        ``(fit, params, dists)`` within ``tol`` and well behaved;
        ``KEEP_KNOT`` when the knot must stay; None when no control point
        is free to move (the caller refits the whole curve).
    """
    _, ctrl, knots = fit
    trial = knots[:r] + knots[r + 1 :]
    count = len(trial) - 4
    first_free = 2 if t_start is not None and count >= 4 else 1
    last_free = count - 3 if t_end is not None and count >= 4 else count - 2
    lo = max(r - 4 - REMOVAL_WINDOW, first_free)
    hi = min(r - 1 + REMOVAL_WINDOW, last_free)
    if lo > hi:
        return None
    # New control points: old ones before and after, the window unknown.
    # The end points, and the tangent points on their rays, stay fixed.
    base = ctrl[: r - 4] + [None] * 4 + ctrl[r + 1 :]
    base[0], base[-1] = ctrl[0], ctrl[-1]
    if first_free == 2:
        base[1] = ctrl[1]
    if last_free == count - 3:
        base[-2] = ctrl[-2]
    a, b = trial[lo], trial[hi + 4]
    inside = [i for i, u in enumerate(params) if a <= u <= b]
    if not inside:
        return KEEP_KNOT
    idx = list(range(inside[0], inside[-1] + 1))
    local_pts = [points[i] for i in idx]
    local_params = [params[i] for i in idx]
    free = hi - lo + 1
    best, previous = None, math.inf
    for it in range(REMOVAL_CORRECTIONS + 1):
        ata = [[0.0] * free for _ in range(free)]
        rhs = [[0.0] * free for _ in range(3)]
        for q, u in zip(local_pts, local_params):
            span = _span(3, trial, count, u)
            basis = _basis(3, trial, span, u)
            first = span - 3
            known = [0.0, 0.0, 0.0]
            items = []
            for k, w in enumerate(basis):
                j = first + k
                if lo <= j <= hi:
                    items.append((j - lo, w))
                else:
                    p = base[j]
                    known[0] += w * p[0]
                    known[1] += w * p[1]
                    known[2] += w * p[2]
            for i, wi in items:
                row = ata[i]
                for j, wj in items:
                    row[j] += wi * wj
                for c in range(3):
                    rhs[c][i] += wi * (q[c] - known[c])
        sols = [solve(ata, rhs[c]) for c in range(3)]
        if any(sol is None for sol in sols):
            if best is None:
                return KEEP_KNOT
            break
        new_ctrl = list(base)
        for i in range(free):
            new_ctrl[lo + i] = (sols[0][i], sols[1][i], sols[2][i])
        curve = (3, new_ctrl, trial)
        local_params, local_dists = _project_each(local_pts, curve, local_params, 1)
        dev = max(local_dists)
        if it == 0 and dev > REMOVAL_PRECHECK * tol:
            return KEEP_KNOT
        if best is None or dev < best[0]:
            best = (dev, curve, local_params, local_dists)
        if dev <= 0.5 * tol or dev / previous > 0.97:
            break
        previous = dev
    dev, curve, local_params, local_dists = best
    if dev > tol:
        return KEEP_KNOT
    # Loops: the stretches between the refitted points and their neighbours.
    lo_i, hi_i = max(0, idx[0] - 1), min(len(points), idx[-1] + 2)
    new_params, new_dists = list(params), list(dists)
    for i, u, d in zip(idx, local_params, local_dists):
        new_params[i], new_dists[i] = u, d
    if _misbehaving(
        points[lo_i:hi_i], new_params[lo_i:hi_i], curve, None, None, tol, True
    ):
        return KEEP_KNOT
    return curve, new_params, new_dists


def _fit_averaged(points, tol, t_start, t_end, limit):
    """Fewest control points below ``limit`` with averaged knots, or None.

    Searches the count by doubling and bisection (the deviation is not
    monotone in the count, so the result is small, not always the least).

    Args:
        points: Points to fit (at least four).
        tol: Tolerance at the points.
        t_start: Unit tangent direction imposed at the start, or None.
        t_end: Unit tangent direction imposed at the end, or None.
        limit: Only counts below this are tried.

    Returns:
        ``(degree, ctrl, knots)`` within ``tol`` with fewer than ``limit``
        control points, or None.
    """
    top = min(limit - 1, len(points))
    if top < 4:
        return None
    cache = {}

    def ok(n: int):
        # The projection distance of the fit is an upper bound of the true
        # deviation, so a pass here is a real pass.
        if n not in cache:
            fit, dev = _fit_core(points, n, t_start, t_end, tol)
            cache[n] = fit if fit is not None and dev <= tol else None
        return cache[n]

    low, high = 3, None
    n = 4
    while n < top:
        if ok(n):
            high = n
            break
        low = n
        n *= 2
    if high is None:
        if not ok(top):
            return None
        high = top
    while high - low > 1:
        mid = (low + high) // 2
        if ok(mid):
            high = mid
        else:
            low = mid
    while high > 4 and ok(high - 1):
        high -= 1
    return ok(high)


def fit_free(
    points: Sequence[Vec3], tol: float, t_start: Vec3 | None, t_end: Vec3 | None
) -> tuple[str, tuple]:
    """Fits a free run with the fewest control points within tolerance.

    Args:
        points: The run's vertices (at least two).
        tol: Tolerance at the vertices.
        t_start: Unit tangent direction imposed at the start, or None.
        t_end: Unit tangent direction imposed at the end, or None.

    Returns:
        ``("nurbs", (degree, ctrl, knots))`` or, if nothing fits,
        ``("polyline", (points,))``.
    """
    pts = list(points)
    m = len(pts)
    if m == 2:
        return "nurbs", (1, pts, [0.0, 0.0, 1.0, 1.0])
    if m == 3:
        if t_start is not None or t_end is not None:
            fit, dev = _fit_core(pts, 4, t_start, t_end, tol)
            if fit is not None and dev <= tol:
                return "nurbs", fit
        fit = fit_with(pts, 3, None, None)
        if fit is not None and max_deviation(pts, *fit) <= tol:
            return "nurbs", fit
        return "polyline", (pts,)
    for ts, te in ((t_start, t_end), (None, None)):
        fit = _fit_adaptive(pts, tol, ts, te)
        # Averaged knots still win on some smooth, evenly spaced runs.
        limit = len(fit[1]) if fit is not None else m + 1
        averaged = _fit_averaged(pts, tol, ts, te, limit)
        if averaged is not None:
            fit = averaged
        if fit is not None:
            return "nurbs", fit
        if ts is None and te is None:
            break
    return "polyline", (pts,)


# Assembly ------------------------------------------------------------------


def _run_points(points: Sequence[Vec3], run: Run) -> list[Vec3]:
    n = len(points)
    if run.kind == "circle":
        return list(points) + [points[0]]
    count = (run.end - run.start) % n or n
    return [points[(run.start + k) % n] for k in range(count + 1)]


def _circumcenter(a: Vec3, b: Vec3, c: Vec3) -> Vec3 | None:
    ab, ac = _sub(b, a), _sub(c, a)
    n = _cross(ab, ac)
    nn = _dot(n, n)
    if nn < 1e-30:
        return None
    term = _add(
        _scale(_cross(n, ab), _dot(ac, ac)), _scale(_cross(ac, n), _dot(ab, ab))
    )
    return _add(a, _scale(term, 1.0 / (2.0 * nn)))


def _arc_tangent(center: Vec3, normal: Vec3, at: Vec3, toward: Vec3) -> Vec3:
    """Unit tangent of a circle at ``at``, oriented toward ``toward``."""
    t = _unit(_cross(normal, _sub(at, center)))
    return t if _dot(t, _sub(toward, at)) >= 0 else _scale(t, -1.0)


def _constrained_center(
    pts: Sequence[Vec3], normal: Vec3, start_dir: Vec3 | None, end_dir: Vec3 | None
) -> Vec3 | None:
    """Centre of an arc tangent to the given line directions at its ends."""
    a, b = pts[0], pts[-1]
    lines = []
    if start_dir is not None:
        lines.append((a, _unit(_cross(normal, start_dir))))
    if end_dir is not None:
        lines.append((b, _unit(_cross(normal, end_dir))))
    if not lines:
        return None
    if len(lines) == 2:
        (p, u), (q, v) = lines
        # p + s u = q + t v, least squares in the plane.
        uv = _dot(u, v)
        denom = 1.0 - uv * uv
        if denom < 1e-12:
            return None
        w = _sub(q, p)
        s = (_dot(w, u) - uv * _dot(w, v)) / denom
        return _add(p, _scale(u, s))
    p, u = lines[0]
    values = []
    for q in pts:
        d = _sub(q, p)
        den = 2.0 * _dot(d, u)
        if abs(den) > 1e-12:
            values.append(_dot(d, d) / den)
    if not values:
        return None
    return _add(p, _scale(u, sum(values) / len(values)))


def _line_dir(points: Sequence[Vec3], run: Run) -> Vec3:
    pts = _run_points(points, run)
    return _unit(_sub(pts[-1], pts[0]))


def _end_tangent(points: Sequence[Vec3], run: Run, at_start: bool) -> Vec3:
    """Forward unit tangent of a primitive run at its start or end."""
    pts = _run_points(points, run)
    if run.kind == "line":
        return _line_dir(points, run)
    if at_start:
        return _arc_tangent(run.center, run.normal, pts[0], pts[1])
    t = _arc_tangent(run.center, run.normal, pts[-1], pts[-2])
    return _scale(t, -1.0)


def _arc_piece(
    points: Sequence[Vec3],
    run: Run,
    tol: float,
    start_dir: Vec3 | None,
    end_dir: Vec3 | None,
):
    pts = _run_points(points, run)
    center, radius = run.center, run.radius
    if start_dir is not None or end_dir is not None:
        c = _constrained_center(pts, run.normal, start_dir, end_dir)
        if c is not None:
            r = _dist(c, pts[0])
            if all(abs(_dist(p, c) - r) <= tol for p in pts):
                center, radius = c, r
    mid_vertex = pts[len(pts) // 2]
    pmid = _add(center, _scale(_unit(_sub(mid_vertex, center)), radius))
    return ("arc", (pts[0], pmid, pts[-1])), center


def rebuild(
    points: Sequence[Vec3],
    closed: bool,
    tol: float,
    corner_angle: float,
    forced_corners: Sequence[int] = (),
) -> list[tuple[str, tuple]]:
    """Rebuilds a faceted polyline into lines, arcs, circles and NURBS.

    Args:
        points: Input vertices.
        closed: True for a closed ring.
        tol: Tolerance at the input vertices.
        corner_angle: Corner angle in radians.
        forced_corners: Indices of input vertices that are corners whatever
            their angle (e.g. kinks of the input curve).

    Returns:
        Pieces in order: ``("line", (p0, p1))``, ``("arc", (p0, pmid, p1))``,
        ``("circle", (center, normal, radius, start))``,
        ``("nurbs", (degree, ctrl, knots))`` or ``("polyline", (points,))``.
        Consecutive pieces share their end vertices exactly.
    """
    eps = tol / 100.0
    pts, kept = [], []
    for i, p in enumerate(points):
        p = (float(p[0]), float(p[1]), float(p[2]))
        if not pts or _dist(p, pts[-1]) > eps:
            pts.append(p)
            kept.append(i)
    if closed:
        while len(pts) > 1 and _dist(pts[0], pts[-1]) <= eps:
            pts.pop()
            kept.pop()
    if len(pts) < 2 or (closed and len(pts) < 3):
        return []
    position = {}
    for new, old in enumerate(kept):
        position[old] = new
    forced = set()
    for i in forced_corners:
        # A removed duplicate maps to the vertex it duplicated.
        j = i
        while j >= 0 and j not in position:
            j -= 1
        if j >= 0:
            forced.add(position[j])
    corners = sorted(set(find_corners(pts, closed, corner_angle)) | forced)
    runs = partition(pts, closed, tol, corners)
    corner_set = set(corners)
    n = len(pts)

    if closed and not corners and len(runs) == 1 and runs[0].kind == "free":
        turns = turning_angles(pts, True)
        s = max(range(n), key=lambda i: turns[i])
        ring = [pts[(s + k) % n] for k in range(n + 1)]
        t = _unit(_sub(pts[(s + 1) % n], pts[(s - 1) % n]))
        return [fit_free(ring, tol, t, t)]

    def neighbour(k: int, offset: int) -> Run | None:
        j = k + offset
        if closed:
            return runs[j % len(runs)] if len(runs) > 1 else None
        return runs[j] if 0 <= j < len(runs) else None

    # Arcs first: their final centres (made tangent to neighbouring lines)
    # give the tangents imposed on neighbouring free runs.
    arc_pieces = {}
    for k, run in enumerate(runs):
        if run.kind != "arc":
            continue
        prev, nxt = neighbour(k, -1), neighbour(k, 1)
        start_dir = (
            _line_dir(pts, prev)
            if prev is not None and prev.kind == "line" and run.start not in corner_set
            else None
        )
        end_dir = (
            _line_dir(pts, nxt)
            if nxt is not None and nxt.kind == "line" and run.end not in corner_set
            else None
        )
        piece, center = _arc_piece(pts, run, tol, start_dir, end_dir)
        arc_pieces[k] = piece
        runs[k] = run._replace(center=center)

    pieces = []
    for k, run in enumerate(runs):
        if run.kind == "arc":
            pieces.append(arc_pieces[k])
            continue
        if run.kind == "circle":
            center, normal, radius = run.center, run.normal, run.radius
            radial = _sub(pts[0], center)
            radial = _sub(radial, _scale(normal, _dot(radial, normal)))
            start = _add(center, _scale(_unit(radial), radius))
            pieces.append(("circle", (center, normal, radius, start)))
            continue
        rp = _run_points(pts, run)
        if run.kind == "line":
            pieces.append(("line", (rp[0], rp[-1])))
            continue
        prev, nxt = neighbour(k, -1), neighbour(k, 1)
        smooth_start = run.start not in corner_set
        smooth_end = run.end not in corner_set
        t_start = (
            _end_tangent(pts, prev, at_start=False)
            if prev is not None and prev.kind in ("line", "arc") and smooth_start
            else None
        )
        t_end = (
            _end_tangent(pts, nxt, at_start=True)
            if nxt is not None and nxt.kind in ("line", "arc") and smooth_end
            else None
        )
        pieces.append(fit_free(rp, tol, t_start, t_end))
    return pieces


def keep_input(before: int, after: int) -> bool:
    """Whether the input curve should be kept instead of its rebuild.

    Args:
        before: Control points of the input curve.
        after: Control points of the rebuilt curve.

    Returns:
        True when the rebuild is heavier than the input.
    """
    return after > before


def joined_point_count(segment_counts: Sequence[int], closed: bool) -> int:
    """Control points of a chain of segments, each joint counted once.

    Segments are counted as they are, without degree elevation: a line has
    2 points, a polyline its vertices, a NURBS its control points. Two
    consecutive segments share their joint point; on a closed chain the last
    segment also shares its end with the start of the first.

    Args:
        segment_counts: Control points of each segment, in order.
        closed: True for a closed chain.

    Returns:
        The number of distinct control points.
    """
    if not segment_counts:
        return 0
    shared = len(segment_counts) if closed else len(segment_counts) - 1
    return sum(segment_counts) - shared
