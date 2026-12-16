"""Run the validated B21 MoDaCor reduction on one raw GDA NeXus file.

This is the same two-step sequence as
``MoDaCor-examples/DLS/B21/pipelines/reduction.md``:

1. write the ``It`` sidecar (see :mod:`saxs_toolbox.b21.it_sidecar`);
2. ``modacor run`` the packaged pipeline with the sample, normalization,
   calibration, mask and defaults sources.

The whole detector stack is processed in memory in one go. Chunked processing
along the frame axis is a TODO (see ``CLAUDE.md``).
"""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from importlib.resources import as_file, files
from pathlib import Path

from .it_sidecar import write_it_sidecar

__all__ = [
    "DEFAULT_CONSTANTS",
    "PIPELINE",
    "WRITE_PATHS",
    "build_modacor_argv",
    "reduce_run",
]

PIPELINE = "B21_basic_reduction.yaml"
DEFAULT_CONSTANTS = "B21_DAWN_constants.yaml"
WRITE_PATHS: tuple[str, ...] = (
    "/sample/signal/signal",
    "/sample/signal/uncertainties",
    "/sample/Q/signal",
)


def build_modacor_argv(
    *,
    pipeline: Path,
    nexus: Path,
    normalization: Path,
    calibration: Path,
    mask: Path,
    constants: Path,
    output: Path,
    write_paths: Sequence[str] = WRITE_PATHS,
) -> list[str]:
    """Return the ``modacor`` argv for one reduction (without the program name)."""
    argv = [
        "run",
        "--pipeline",
        str(pipeline),
        "--hdf-source",
        f"sample={nexus}",
        "--hdf-source",
        f"normalization={normalization}",
        "--hdf-source",
        f"calibration={calibration}",
        "--hdf-source",
        f"mask={mask}",
        "--yaml-source",
        f"defaults={constants}",
        "--write-hdf",
        str(output),
    ]
    for path in write_paths:
        argv += ["--write-path", path]
    return argv


def _run_modacor(argv: list[str]) -> int:
    # Imported lazily so the sidecar and the CLI do not require modacor at import.
    from modacor.cli import main as modacor_main

    return modacor_main(argv)


def reduce_run(
    nexus: Path | str,
    calibration: Path | str,
    mask: Path | str,
    output: Path | str,
    *,
    constants: Path | str | None = None,
    workdir: Path | str | None = None,
    overwrite: bool = False,
) -> Path:
    """Reduce one B21 NeXus file and return the path of the written HDF5 output.

    ``constants`` defaults to the packaged ``B21_DAWN_constants.yaml``. The ``It``
    sidecar is written to a temporary directory inside ``workdir`` (the system
    temporary directory if not given) and removed afterwards.
    """
    nexus = Path(nexus).resolve()
    output = Path(output).resolve()
    for label, path in (
        ("nexus", nexus),
        ("calibration", calibration),
        ("mask", mask),
    ):
        if not Path(path).is_file():
            raise FileNotFoundError(f"{label} file not found: {path}")
    if constants is not None and not Path(constants).is_file():
        raise FileNotFoundError(f"constants file not found: {constants}")
    if output.exists() and not overwrite:
        raise FileExistsError(f"{output} exists; pass --overwrite to replace it.")
    output.parent.mkdir(parents=True, exist_ok=True)

    package = files("saxs_toolbox")
    with (
        tempfile.TemporaryDirectory(dir=workdir) as tmp,
        as_file(package / "pipelines" / PIPELINE) as pipeline,
        as_file(package / "config" / DEFAULT_CONSTANTS) as default_constants,
    ):
        sidecar = Path(tmp) / f"{nexus.stem}_it.h5"
        write_it_sidecar(nexus, sidecar)
        argv = build_modacor_argv(
            pipeline=pipeline,
            nexus=nexus,
            normalization=sidecar,
            calibration=Path(calibration).resolve(),
            mask=Path(mask).resolve(),
            constants=Path(constants).resolve() if constants else default_constants,
            output=output,
        )
        status = _run_modacor(argv)
    if status != 0:
        raise RuntimeError(f"modacor run exited with status {status}")
    return output
