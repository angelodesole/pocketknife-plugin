"""Pure-Python gap logic for pkGapCurves (no Rhino).

Builds on ``intervals``: runs of a curve lying inside a gap circle are found
from classified pieces, and the parts of a curve outside the cut gaps are the
pieces to keep.
"""

from __future__ import annotations

from collections.abc import Sequence

from pocketknife.intervals import (
    BOUNDARY,
    OUTSIDE,
    Piece,
    in_interval,
    keep_pieces,
    merge_same_state,
    split_domain,
)


def inside_runs(
    pieces: list[Piece], closed: bool, domain: tuple[float, float]
) -> list[Piece]:
    """Merges classified pieces and returns the inside runs.

    Args:
        pieces: Pieces classified ``INSIDE``, ``OUTSIDE`` or ``DROP``, in
            domain order (seam piece last).
        closed: True for a closed curve.
        domain: Curve domain ``(min, max)``.

    Returns:
        The ``INSIDE`` runs after merging, in order.
    """
    return keep_pieces(merge_same_state(pieces, closed, domain), keep_inside=True)


def run_containing(
    runs: list[Piece], t: float, domain: tuple[float, float]
) -> Piece | None:
    """Finds the run holding a parameter.

    Args:
        runs: Runs, a seam-wrapping one having ``t0 > t1``.
        t: Parameter to look for.
        domain: Curve domain ``(min, max)``, unused except for the contract
            that ``t`` lies inside it.

    Returns:
        The run whose interval holds ``t``, else None.
    """
    del domain
    for run in runs:
        if in_interval(t, run.t0, run.t1):
            return run
    return None


def kept_pieces(
    domain: tuple[float, float],
    closed: bool,
    gaps: Sequence[tuple[float, float]],
    param_tol: float,
) -> list[Piece]:
    """The parts of a curve outside every gap.

    Args:
        domain: Curve domain ``(min, max)``.
        closed: True for a closed curve.
        gaps: Parameter intervals to cut away; they may overlap, and on a
            closed curve may wrap the seam (``lo > hi``).
        param_tol: Parameters closer than this are the same cut.

    Returns:
        The remaining parts as ``OUTSIDE`` pieces; empty when the gaps cover
        the whole curve.
    """
    pieces = split_domain(domain, [], gaps, closed, param_tol)
    pieces = [p._replace(state=OUTSIDE) if p.state != BOUNDARY else p for p in pieces]
    merged = merge_same_state(pieces, closed, domain)
    return keep_pieces(merged, keep_inside=False)
