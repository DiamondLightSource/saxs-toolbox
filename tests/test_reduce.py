from pathlib import Path

import h5py
import numpy as np
import pytest

from saxs_toolbox.b21 import reduce as reduce_module
from saxs_toolbox.b21.it_sidecar import DETECTOR_PATH, IT_SIDECAR_PATH, IT_SOURCE_PATH
from saxs_toolbox.b21.reduce import (
    DEFAULT_CONSTANTS,
    PIPELINE,
    WRITE_PATHS,
    build_modacor_argv,
    reduce_run,
)

# The command recorded in MoDaCor-examples/DLS/B21/pipelines/reduction.md.
REFERENCE_ARGV = [
    "run",
    "--pipeline",
    "B21_DAWN_crosscheck.yaml",
    "--hdf-source",
    "sample=../data/b21-478803.nxs",
    "--hdf-source",
    "normalization=../work/it/b21-478803_it.h5",
    "--hdf-source",
    "calibration=../data/processing/calibration_file_140926.nxs",
    "--hdf-source",
    "mask=../data/processing/mask_file_140926.nxs",
    "--yaml-source",
    "defaults=../config/B21_DAWN_constants.yaml",
    "--write-hdf",
    "../work/dawn_crosscheck/b21-478803.h5",
    "--write-path",
    "/sample/signal/signal",
    "--write-path",
    "/sample/signal/uncertainties",
    "--write-path",
    "/sample/Q/signal",
]


def test_argv_matches_reduction_md():
    argv = build_modacor_argv(
        pipeline=Path("B21_DAWN_crosscheck.yaml"),
        nexus=Path("../data/b21-478803.nxs"),
        normalization=Path("../work/it/b21-478803_it.h5"),
        calibration=Path("../data/processing/calibration_file_140926.nxs"),
        mask=Path("../data/processing/mask_file_140926.nxs"),
        constants=Path("../config/B21_DAWN_constants.yaml"),
        output=Path("../work/dawn_crosscheck/b21-478803.h5"),
    )
    assert argv == REFERENCE_ARGV


def test_argv_custom_write_paths():
    argv = build_modacor_argv(
        pipeline=Path("p.yaml"),
        nexus=Path("n.nxs"),
        normalization=Path("it.h5"),
        calibration=Path("c.nxs"),
        mask=Path("m.nxs"),
        constants=Path("k.yaml"),
        output=Path("o.h5"),
        write_paths=["/a", "/b"],
    )
    assert argv[-4:] == ["--write-path", "/a", "--write-path", "/b"]
    assert argv.count("--write-path") == 2


@pytest.fixture
def inputs(tmp_path: Path) -> dict[str, Path]:
    """Synthetic raw NeXus plus placeholder calibration, mask and constants."""
    raw = tmp_path / "b21-000001.nxs"
    with h5py.File(raw, "w") as handle:
        handle.create_dataset(IT_SOURCE_PATH, data=np.array([[10.0, 20.0, 30.0]]))
        handle.create_dataset(DETECTOR_PATH, data=np.zeros((1, 3, 4, 3)))
    calibration = tmp_path / "calibration.nxs"
    mask = tmp_path / "mask.nxs"
    constants = tmp_path / "constants.yaml"
    for path in (calibration, mask, constants):
        path.write_text("placeholder")
    return {
        "nexus": raw,
        "calibration": calibration,
        "mask": mask,
        "constants": constants,
        "output": tmp_path / "out" / "reduced.h5",
        "workdir": tmp_path / "work",
    }


class FakeModacor:
    """Stands in for ``modacor.cli.main``; records argv and inspects the sidecar."""

    def __init__(self, status: int = 0):
        self.status = status
        self.argv: list[str] | None = None
        self.sidecar: Path | None = None
        self.sidecar_shape: tuple[int, ...] | None = None
        self.pipeline_existed = False
        self.constants_existed = False

    def __call__(self, argv: list[str]) -> int:
        self.argv = argv
        sources = _sources(argv)
        self.sidecar = Path(sources["normalization"])
        with h5py.File(self.sidecar, "r") as handle:
            dataset = handle[IT_SIDECAR_PATH]
            assert isinstance(dataset, h5py.Dataset)
            self.sidecar_shape = dataset.shape
        self.pipeline_existed = Path(_option(argv, "--pipeline")).is_file()
        self.constants_existed = Path(sources["defaults"]).is_file()
        return self.status


def _option(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


def _sources(argv: list[str]) -> dict[str, str]:
    """Map source name to path for every --hdf-source/--yaml-source pair."""
    pairs = [
        argv[i + 1]
        for i, arg in enumerate(argv)
        if arg in ("--hdf-source", "--yaml-source")
    ]
    return dict(pair.split("=", 1) for pair in pairs)


@pytest.fixture
def fake_modacor(monkeypatch: pytest.MonkeyPatch) -> FakeModacor:
    fake = FakeModacor()
    monkeypatch.setattr(reduce_module, "_run_modacor", fake)
    return fake


def test_reduce_run_writes_sidecar_and_calls_modacor(
    inputs: dict[str, Path], fake_modacor: FakeModacor
):
    inputs["workdir"].mkdir()

    result = reduce_run(
        inputs["nexus"],
        inputs["calibration"],
        inputs["mask"],
        inputs["output"],
        constants=inputs["constants"],
        workdir=inputs["workdir"],
    )

    assert result == inputs["output"].resolve()
    assert inputs["output"].parent.is_dir()
    argv = fake_modacor.argv
    assert argv is not None
    assert argv[0] == "run"
    assert Path(_option(argv, "--pipeline")).name == PIPELINE
    assert fake_modacor.pipeline_existed
    assert _option(argv, "--write-hdf") == str(inputs["output"].resolve())
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "--write-path"] == list(
        WRITE_PATHS
    )
    sources = _sources(argv)
    assert sources["sample"] == str(inputs["nexus"].resolve())
    assert sources["calibration"] == str(inputs["calibration"].resolve())
    assert sources["mask"] == str(inputs["mask"].resolve())
    assert sources["defaults"] == str(inputs["constants"].resolve())

    # The sidecar was written inside workdir before modacor ran, then cleaned up.
    sidecar = fake_modacor.sidecar
    assert sidecar is not None
    assert sidecar.name == "b21-000001_it.h5"
    assert sidecar.is_relative_to(inputs["workdir"].resolve())
    assert fake_modacor.sidecar_shape == (1, 3, 1, 1)
    assert not sidecar.exists()
    assert list(inputs["workdir"].iterdir()) == []


def test_reduce_run_uses_packaged_constants_by_default(
    inputs: dict[str, Path], fake_modacor: FakeModacor
):
    reduce_run(inputs["nexus"], inputs["calibration"], inputs["mask"], inputs["output"])

    assert fake_modacor.argv is not None
    defaults = Path(_sources(fake_modacor.argv)["defaults"])
    assert defaults.name == DEFAULT_CONSTANTS
    assert fake_modacor.constants_existed


@pytest.mark.parametrize("missing", ["nexus", "calibration", "mask", "constants"])
def test_reduce_run_rejects_missing_input(
    inputs: dict[str, Path], fake_modacor: FakeModacor, missing: str
):
    inputs[missing].unlink()

    with pytest.raises(FileNotFoundError, match=missing):
        reduce_run(
            inputs["nexus"],
            inputs["calibration"],
            inputs["mask"],
            inputs["output"],
            constants=inputs["constants"],
        )
    assert fake_modacor.argv is None


def test_reduce_run_refuses_existing_output(
    inputs: dict[str, Path], fake_modacor: FakeModacor
):
    inputs["output"].parent.mkdir()
    inputs["output"].write_text("existing")

    with pytest.raises(FileExistsError):
        reduce_run(
            inputs["nexus"], inputs["calibration"], inputs["mask"], inputs["output"]
        )
    assert fake_modacor.argv is None
    assert inputs["output"].read_text() == "existing"


def test_reduce_run_overwrite_allows_existing_output(
    inputs: dict[str, Path], fake_modacor: FakeModacor
):
    inputs["output"].parent.mkdir()
    inputs["output"].write_text("existing")

    reduce_run(
        inputs["nexus"],
        inputs["calibration"],
        inputs["mask"],
        inputs["output"],
        overwrite=True,
    )
    assert fake_modacor.argv is not None


def test_reduce_run_raises_on_modacor_failure(
    inputs: dict[str, Path], fake_modacor: FakeModacor
):
    fake_modacor.status = 2

    with pytest.raises(RuntimeError, match="status 2"):
        reduce_run(
            inputs["nexus"], inputs["calibration"], inputs["mask"], inputs["output"]
        )
