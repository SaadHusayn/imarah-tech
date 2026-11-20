import numpy as np
import pytest

from face_attendance.enrollment_store import EnrollmentStore


@pytest.fixture
def store(tmp_path):
    s = EnrollmentStore(tmp_path / "test.db")
    yield s
    s.close()


def test_add_and_read_roundtrip(store):
    vec = np.arange(1, 129, dtype=np.float32)
    store.add_template("w1", "sface", vec)
    out = store.templates_for("w1")
    assert len(out) == 1
    assert np.array_equal(out[0], vec)
    assert out[0].dtype == np.float32


def test_gallery_filters_by_model(store):
    store.add_template("w1", "sface", np.ones(128))
    store.add_template("w2", "buffalo_l", np.ones(512))
    sface = store.gallery("sface")
    assert [w for w, _ in sface] == ["w1"]
    assert sface[0][1].size == 128
    assert [w for w, _ in store.gallery("buffalo_l")] == ["w2"]


def test_delete_worker_removes_all_templates(store):
    store.add_template("w1", "sface", np.ones(128))
    store.add_template("w1", "sface", np.full(128, 2.0))
    store.add_template("w2", "sface", np.ones(128))
    assert store.delete_worker("w1") == 2
    assert store.count("w1") == 0
    assert store.count("w2") == 1


def test_delete_unknown_worker_returns_zero(store):
    assert store.delete_worker("nobody") == 0


def test_rejects_invalid_embeddings(store):
    for bad in (np.zeros(128), np.array([1.0, np.nan]), np.ones((2, 2)), []):
        with pytest.raises(ValueError):
            store.add_template("w1", "sface", bad)
    assert store.count("w1") == 0


def test_rejects_empty_ids(store):
    with pytest.raises(ValueError):
        store.add_template("", "sface", np.ones(128))
    with pytest.raises(ValueError):
        store.add_template("w1", "  ", np.ones(128))


def test_persists_across_reopen(tmp_path):
    path = tmp_path / "persist.db"
    first = EnrollmentStore(path)
    first.add_template("w1", "sface", np.ones(128))
    first.close()
    second = EnrollmentStore(path)
    assert second.count("w1") == 1
    second.close()


def test_worker_ids_sorted_unique(store):
    store.add_template("b", "sface", np.ones(128))
    store.add_template("a", "sface", np.ones(128))
    store.add_template("a", "sface", np.full(128, 2.0))
    assert store.worker_ids() == ["a", "b"]
