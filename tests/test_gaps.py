from __future__ import annotations

from pocketknife.gaps import inside_runs, kept_pieces, run_containing
from pocketknife.intervals import INSIDE, OUTSIDE, Piece

D = (0.0, 10.0)


def test_touch_inside_does_not_end_run():
    pieces = [
        Piece(0, 3, OUTSIDE),
        Piece(3, 5, INSIDE),
        Piece(5, 7, INSIDE),
        Piece(7, 10, OUTSIDE),
    ]
    assert inside_runs(pieces, False, D) == [Piece(3, 7, INSIDE)]


def test_two_runs_on_one_curve():
    pieces = [
        Piece(0, 2, INSIDE),
        Piece(2, 6, OUTSIDE),
        Piece(6, 8, INSIDE),
        Piece(8, 10, OUTSIDE),
    ]
    assert inside_runs(pieces, False, D) == [Piece(0, 2, INSIDE), Piece(6, 8, INSIDE)]


def test_closed_run_across_seam():
    pieces = [Piece(1, 9, OUTSIDE), Piece(9, 1, INSIDE)]
    runs = inside_runs(pieces, True, D)
    assert runs == [Piece(9, 1, INSIDE)]
    assert run_containing(runs, 0.5, D) == Piece(9, 1, INSIDE)
    assert run_containing(runs, 5, D) is None


def test_one_gap_on_a_line():
    assert kept_pieces(D, False, [(4, 6)], 1e-9) == [
        Piece(0, 4, OUTSIDE),
        Piece(6, 10, OUTSIDE),
    ]


def test_overlapping_gaps_merge():
    assert kept_pieces(D, False, [(3, 5), (4, 6)], 1e-9) == [
        Piece(0, 3, OUTSIDE),
        Piece(6, 10, OUTSIDE),
    ]


def test_gap_at_open_end_shortens():
    assert kept_pieces(D, False, [(8, 10)], 1e-9) == [Piece(0, 8, OUTSIDE)]


def test_closed_curve_one_gap_is_one_piece():
    assert kept_pieces(D, True, [(4, 6)], 1e-9) == [Piece(6, 4, OUTSIDE)]


def test_closed_gap_across_seam():
    assert kept_pieces(D, True, [(9, 1)], 1e-9) == [Piece(1, 9, OUTSIDE)]


def test_closed_two_gaps_two_pieces():
    assert kept_pieces(D, True, [(2, 3), (6, 7)], 1e-9) == [
        Piece(3, 6, OUTSIDE),
        Piece(7, 2, OUTSIDE),
    ]


def test_gaps_cover_whole_curve():
    assert kept_pieces(D, False, [(0, 6), (5, 10)], 1e-9) == []
