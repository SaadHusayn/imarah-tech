import pytest

from face_attendance.recognition import MATCHED, UNCERTAIN, UNKNOWN, recognize

A = [1.0, 0.0, 0.0]
B = [0.0, 1.0, 0.0]
KW = dict(match_threshold=0.5, unknown_threshold=0.2, margin=0.1)


def test_clear_match():
    r = recognize([1.0, 0.0, 0.0], [("A", A), ("B", B)], **KW)
    assert r.outcome == MATCHED
    assert r.worker_id == "A"
    assert r.score == pytest.approx(1.0)
    assert r.runner_up_score == pytest.approx(0.0)


def test_unknown_when_below_unknown_threshold():
    r = recognize([0.0, 0.0, 1.0], [("A", A), ("B", B)], **KW)
    assert r.outcome == UNKNOWN
    assert r.worker_id is None


def test_uncertain_between_thresholds():
    r = recognize([0.4, 0.0, 0.9165151390], [("A", A), ("B", B)], **KW)
    assert r.outcome == UNCERTAIN
    assert r.worker_id is None
    assert r.score == pytest.approx(0.4, abs=1e-3)


def test_uncertain_when_runner_up_too_close():
    close_b = [1.0, 0.1, 0.0]
    r = recognize([1.0, 0.05, 0.0], [("A", A), ("B", close_b)], **KW)
    assert r.outcome == UNCERTAIN
    assert r.worker_id is None
    assert r.score > 0.9 and r.runner_up_score > 0.9


def test_empty_gallery_is_unknown():
    r = recognize(A, [], **KW)
    assert r.outcome == UNKNOWN
    assert r.worker_id is None
    assert r.score is None


def test_best_template_per_worker_counts():
    gallery = [("A", [0.0, 0.0, 1.0]), ("A", A), ("B", B)]
    r = recognize([1.0, 0.0, 0.0], gallery, **KW)
    assert r.outcome == MATCHED
    assert r.worker_id == "A"


def test_single_worker_needs_no_margin():
    r = recognize([1.0, 0.0, 0.0], [("A", A)], **KW)
    assert r.outcome == MATCHED
    assert r.runner_up_score is None


def test_invalid_parameters_rejected():
    with pytest.raises(ValueError):
        recognize(A, [("A", A)], match_threshold=0.2, unknown_threshold=0.5, margin=0.1)
    with pytest.raises(ValueError):
        recognize(A, [("A", A)], match_threshold=0.5, unknown_threshold=0.2, margin=-0.1)


def test_dimension_mismatch_raises():
    with pytest.raises(ValueError):
        recognize([1.0, 0.0], [("A", A)], **KW)


def test_zero_embedding_raises():
    with pytest.raises(ValueError):
        recognize([0.0, 0.0, 0.0], [("A", A)], **KW)

