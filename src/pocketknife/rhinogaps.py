"""Rhino adapter for cutting gaps in curves around points (pkGapCurves).

Only importable inside Rhino 8 (CPython 3.9 runtime). The interval logic is
in ``pocketknife.gaps`` and ``pocketknife.intervals``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import NamedTuple

import Rhino.Geometry as rg
from Rhino.Geometry.Intersect import Intersection

from pocketknife.gaps import inside_runs, kept_pieces, run_containing
from pocketknife.intervals import (
    DROP,
    INSIDE,
    OUTSIDE,
    Piece,
    in_interval,
    piece_mid,
    split_domain,
)

_ANGLE_TOL = math.radians(1.0)
# Axis of the gap spheres. A sphere brep has its seam meridian and poles on
# the axes of its plane; a skewed axis keeps them off the usual directions
# of drawn lines (a horizontal line through the centre would cross the seam
# of a World-aligned sphere).
_SPHERE_AXIS = rg.Vector3d(0.31, 0.47, 0.83)


class GapResult(NamedTuple):
    """Result of ``gap_curves``.

    Attributes:
        pieces: New curves, the kept parts of the cut inputs.
        origins: Index in ``curves`` of each piece.
        cut: Inputs that got at least one gap; replace them by their pieces.
        inside: Inputs left untouched because a gap covers them (or every
            kept part would be no longer than the tolerance).
        failed: Inputs left untouched because Rhino could not trim them.
        used: Indices in ``points`` that made at least one gap on a cut curve.
        gaps: Gaps made on cut curves, merged gaps counted once per input gap.
        gap_counts: Gaps made on each cut curve, by index in ``curves``.
        used_by: Indices in ``points`` that made a gap on each cut curve, by
            index in ``curves``.
    """

    pieces: list
    origins: list
    cut: list
    inside: list
    failed: list
    used: list
    gaps: int
    gap_counts: dict
    used_by: dict


def _domain(curve: rg.Curve) -> tuple[float, float]:
    return (curve.Domain.Min, curve.Domain.Max)


def _param_tol(curve: rg.Curve, tol: float) -> float:
    return tol * curve.Domain.Length / max(curve.GetLength(), tol)


def _length(curve: rg.Curve, piece: Piece) -> float:
    if piece.t0 <= piece.t1:
        return curve.GetLength(rg.Interval(piece.t0, piece.t1))
    domain = curve.Domain
    return curve.GetLength(rg.Interval(piece.t0, domain.Max)) + curve.GetLength(
        rg.Interval(domain.Min, piece.t1)
    )


def _trim(curve: rg.Curve, piece: Piece):
    """Trims a piece, keeping the curve type across the seam of a closed curve.

    ``Trim`` across the seam returns a two-segment ``PolyCurve``; moving the
    seam to the piece start first keeps a circle an arc and a polyline a
    polyline. The seam move keeps the parameter scale, so the piece end lies
    one domain length further on.
    """
    if piece.t0 <= piece.t1 or not curve.IsClosed:
        return curve.Trim(piece.t0, piece.t1)
    moved = curve.DuplicateCurve()
    if not moved.ChangeClosedCurveSeam(piece.t0):
        return curve.Trim(piece.t0, piece.t1)
    return moved.Trim(moved.Domain.Min, piece.t1 + curve.Domain.Length)


def _crossings(curve: rg.Curve, brep: rg.Brep, tol: float) -> list[float]:
    """Curve parameters where the curve meets a brep; empty on failure."""
    # Overload (curve, brep, tol, angleTol, out double[] t): pythonnet returns
    # the out-parameter in a tuple, (ok, t).
    result = Intersection.CurveBrep(curve, brep, tol, _ANGLE_TOL)
    if not isinstance(result, tuple) or not result[0]:
        return []
    params = result[-1]
    return [float(t) for t in params] if params is not None else []


def _sphere_runs(
    curve: rg.Curve, center: rg.Point3d, radius: float, tol: float
) -> list[Piece]:
    """Runs of a curve inside a sphere, longer than ``tol``.

    Args:
        curve: The curve.
        center: Sphere centre.
        radius: Sphere radius.
        tol: Absolute tolerance; pieces no longer than this are dropped.

    Returns:
        The ``INSIDE`` runs in domain order; a seam-wrapping run has
        ``t0 > t1``.
    """
    if radius <= 0.0:
        return []
    domain = _domain(curve)
    closed = curve.IsClosed
    brep = rg.Sphere(rg.Plane(center, _SPHERE_AXIS), radius).ToBrep()
    crossings = _crossings(curve, brep, tol) if brep is not None else []
    pieces = split_domain(domain, crossings, [], closed, _param_tol(curve, tol))
    classified = []
    for piece in pieces:
        if _length(curve, piece) <= tol:
            state = DROP
        else:
            mid = curve.PointAt(piece_mid(piece, domain))
            state = INSIDE if mid.DistanceTo(center) <= radius else OUTSIDE
        classified.append(piece._replace(state=state))
    return inside_runs(classified, closed, domain)


def _closest_in_run(
    curve: rg.Curve, point: rg.Point3d, run: Piece, tol: float
) -> float | None:
    """Closest-point parameter of ``point`` on the stretch ``run`` of a curve.

    The closest point is found on the trimmed run, then mapped back to the
    curve. ``curve.ClosestPoint`` may land on another branch through the
    same 3D point (a self-crossing), so a parameter outside the run is
    searched again locally, seeded inside the run. If the run cannot be
    trimmed, the local search goes toward ``point`` itself. Returns None
    when no parameter inside the run is found.
    """
    seed = piece_mid(run, _domain(curve))
    target = point
    sub = curve.Trim(run.t0, run.t1)
    ok, s = sub.ClosestPoint(point) if sub is not None else (False, 0.0)
    if ok:
        target = sub.PointAt(s)
        ok, t = curve.ClosestPoint(target)
        if (
            ok
            and in_interval(t, run.t0, run.t1)
            and curve.PointAt(t).DistanceTo(target) <= tol
        ):
            return t
    # Trim failed or the map-back left the run: search from inside the run
    # (toward ``point`` itself when there is no trimmed run).
    ok, t = curve.LocalClosestPoint(target, seed)
    if ok and in_interval(t, run.t0, run.t1):
        return t
    return None


def _ends_on_sphere(
    curve: rg.Curve, hole: Piece, center: rg.Point3d, radius: float, tol: float
) -> bool:
    """True if both ends of a gap lie on its sphere or at an open curve end.

    A closed curve lying entirely inside the sphere (one run over the whole
    domain) also passes. A missed crossing would make a gap end elsewhere.
    """
    lo, hi = _domain(curve)
    ptol = _param_tol(curve, tol)
    if curve.IsClosed and abs(hole.t0 - lo) <= ptol and abs(hole.t1 - hi) <= ptol:
        return True
    for t in (hole.t0, hole.t1):
        at_end = abs(t - lo) <= ptol or abs(t - hi) <= ptol
        if at_end and not curve.IsClosed:
            continue
        if abs(curve.PointAt(t).DistanceTo(center) - radius) > tol:
            return False
    return True


def _box(curve: rg.Curve, pad: float) -> tuple:
    box = curve.GetBoundingBox(False)
    return (
        box.Min.X - pad,
        box.Min.Y - pad,
        box.Min.Z - pad,
        box.Max.X + pad,
        box.Max.Y + pad,
        box.Max.Z + pad,
    )


def _in_box(point: rg.Point3d, box: tuple) -> bool:
    return (
        box[0] <= point.X <= box[3]
        and box[1] <= point.Y <= box[4]
        and box[2] <= point.Z <= box[5]
    )


def gap_curves(
    curves: Sequence, points: Sequence, gap: float, distance: float, tol: float
) -> GapResult:
    """Cuts a gap in curves around each point near them.

    For every point and every pass of a curve within ``distance`` of it, the
    stretch of the curve inside the sphere of diameter ``gap`` centred on the
    pass's closest point is removed. Gaps on one curve merge when they
    overlap.

    Args:
        curves: Curves to cut (``Rhino.Geometry.Curve``).
        points: Gap points (``Point3d``).
        gap: Gap diameter.
        distance: Largest distance from a point to a curve pass.
        tol: Absolute tolerance.

    Returns:
        The gap result. Inputs not listed in ``cut``, ``inside`` or
        ``failed`` got no gap.
    """
    result = GapResult([], [], [], [], [], [], 0, {}, {})
    used: set[int] = set()
    gaps = 0
    for k, curve in enumerate(curves):
        if curve is None:
            continue
        box = _box(curve, distance)
        domain = _domain(curve)
        intervals, makers = [], set()
        for j, point in enumerate(points):
            if not _in_box(point, box):
                continue
            ok, t = curve.ClosestPoint(point)
            if not ok or curve.PointAt(t).DistanceTo(point) > distance:
                continue
            for run in _sphere_runs(curve, point, distance, tol):
                t = _closest_in_run(curve, point, run, tol)
                if t is None:
                    continue
                center = curve.PointAt(t)
                spots = _sphere_runs(curve, center, gap / 2.0, tol)
                hole = run_containing(spots, t, domain)
                if hole is None or not _ends_on_sphere(
                    curve, hole, center, gap / 2.0, tol
                ):
                    # No gap here: a gap not ending on its sphere comes from
                    # a missed crossing.
                    continue
                intervals.append((hole.t0, hole.t1))
                makers.add(j)
        if not intervals:
            continue
        kept = kept_pieces(domain, curve.IsClosed, intervals, _param_tol(curve, tol))
        kept = [p for p in kept if _length(curve, p) > tol]
        if not kept:
            result.inside.append(k)
            continue
        trimmed = [_trim(curve, p) for p in kept]
        if any(c is None or not c.IsValid for c in trimmed):
            # Never lose geometry: leave the curve as it is.
            result.failed.append(k)
            continue
        result.cut.append(k)
        result.pieces.extend(trimmed)
        result.origins.extend([k] * len(trimmed))
        used |= makers
        gaps += len(intervals)
        result.gap_counts[k] = len(intervals)
        result.used_by[k] = sorted(makers)
    result.used.extend(sorted(used))
    return result._replace(gaps=gaps)
