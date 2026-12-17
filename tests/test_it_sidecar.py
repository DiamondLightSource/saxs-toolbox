from pathlib import Path

import h5py
import numpy as np
import pytest

from saxs_toolbox.b21.it_sidecar import (
    DETECTOR_PATH,
    IT_SIDECAR_PATH,
    IT_SOURCE_PATH,
    write_it_sidecar,
)


def _make_raw(
    path: Path, it: np.ndarray, detector_shape: tuple[int, ...] | None = None
) -> Path:
    """Write a minimal GDA-like NeXus file holding It and a detector stack."""
    if detector_shape is None:
        detector_shape = it.shape + (4, 3)
    with h5py.File(path, "w") as handle:
        handle.create_dataset(IT_SOURCE_PATH, data=it)
        handle.create_dataset(DETECTOR_PATH, data=np.zeros(detector_shape))
    return path


@pytest.fixture
def it_values() -> np.ndarray:
    return np.arange(1, 6, dtype=np.int64).reshape(1, 5) * 1000


def test_writes_reshaped_it(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)
    out = tmp_path / "sidecar.h5"

    shape = write_it_sidecar(raw, out)

    assert shape == (1, 5, 1, 1)
    with h5py.File(out, "r") as handle:
        dataset = handle[IT_SIDECAR_PATH]
        assert isinstance(dataset, h5py.Dataset)
        assert dataset.shape == (1, 5, 1, 1)
        assert dataset.dtype == np.float64
        np.testing.assert_array_equal(dataset[()].reshape(1, 5), it_values)
        assert dataset.attrs["units"] == "count"
        assert dataset.attrs["source_file"] == "raw.nxs"
        assert dataset.attrs["source_path"] == IT_SOURCE_PATH


def test_raw_file_is_untouched(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)
    before = raw.read_bytes()

    write_it_sidecar(raw, tmp_path / "sidecar.h5")

    assert raw.read_bytes() == before


def test_creates_output_directory(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)
    out = tmp_path / "nested" / "dir" / "sidecar.h5"

    write_it_sidecar(raw, out)

    assert out.is_file()


def test_refuses_existing_output(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)
    out = tmp_path / "sidecar.h5"
    out.write_bytes(b"existing")

    with pytest.raises(FileExistsError):
        write_it_sidecar(raw, out)
    assert out.read_bytes() == b"existing"


def test_overwrite_replaces_output(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)
    out = tmp_path / "sidecar.h5"
    out.write_bytes(b"existing")

    write_it_sidecar(raw, out, overwrite=True)

    with h5py.File(out, "r") as handle:
        assert IT_SIDECAR_PATH in handle


def test_refuses_to_write_over_raw_file(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values)

    with pytest.raises(ValueError, match="must not be the raw master"):
        write_it_sidecar(raw, raw, overwrite=True)


def test_rejects_it_detector_shape_mismatch(tmp_path: Path, it_values: np.ndarray):
    raw = _make_raw(tmp_path / "raw.nxs", it_values, detector_shape=(1, 4, 4, 3))

    with pytest.raises(ValueError, match="does not match the detector"):
        write_it_sidecar(raw, tmp_path / "sidecar.h5")
