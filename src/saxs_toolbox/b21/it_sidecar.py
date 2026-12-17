"""Write the B21 ``It`` monitor sidecar used by the B21 reduction pipeline.

Ported unchanged in behaviour from
``MoDaCor-examples/DLS/B21/pipelines/b21_it_sidecar.py``.

The raw GDA master stores the integrating beamstop monitor as
``/entry1/It/data`` with shape ``(1, n_frames)``. MoDaCor's ``Divide`` step uses
strict numpy broadcasting, so the divisor must have one trailing singleton axis
per detector dimension: ``(1, n_frames, 1, 1)``. This module copies ``It`` into
that layout at ``/modacor/normalization/It`` (units ``count``) in a separate
file, leaving the raw data untouched. The result is registered as the
pipeline's ``normalization`` source.

TODO: This should eventually become deprecated once if the beamstop monitor is
written with the correct dimensions somewhere, so a value can be readily
associated with a frame.
"""

from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np

__all__ = [
    "DETECTOR_PATH",
    "DETECTOR_RANK",
    "IT_SIDECAR_PATH",
    "IT_SOURCE_PATH",
    "write_it_sidecar",
]

IT_SOURCE_PATH = "/entry1/It/data"
DETECTOR_PATH = "/entry1/instrument/detector/data"
IT_SIDECAR_PATH = "/modacor/normalization/It"
DETECTOR_RANK = 2


def write_it_sidecar(
    raw_master: Path | str, output: Path | str, *, overwrite: bool = False
) -> tuple[int, ...]:
    """Write ``It`` reshaped for detector broadcasting and return its shape."""
    raw_master = Path(raw_master).resolve()
    output = Path(output).resolve()
    if output == raw_master:
        raise ValueError("The sidecar output must not be the raw master file.")
    if output.exists() and not overwrite:
        raise FileExistsError(
            f"{output} exists; pass overwrite=True (or --overwrite) to replace it."
        )

    with h5py.File(raw_master, "r") as raw:
        it = np.asarray(raw[IT_SOURCE_PATH][()], dtype=float)  # type: ignore[index]
        frame_shape = tuple(raw[DETECTOR_PATH].shape[:-DETECTOR_RANK])  # type: ignore[union-attr]
    if it.shape != frame_shape:
        raise ValueError(
            f"{IT_SOURCE_PATH} shape {it.shape} does not match the detector "
            f"frame shape {frame_shape}."
        )

    sidecar = it.reshape(it.shape + (1,) * DETECTOR_RANK)
    output.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(output, "w") as handle:
        dataset = handle.create_dataset(IT_SIDECAR_PATH, data=sidecar)
        dataset.attrs["units"] = "count"
        dataset.attrs["source_file"] = raw_master.name
        dataset.attrs["source_path"] = IT_SOURCE_PATH
        dataset.attrs["description"] = (
            "B21 It monitor reshaped to broadcast over detector y/x axes."
        )
    return tuple(sidecar.shape)
