import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from saxs_toolbox import __version__
from saxs_toolbox.__main__ import main


def test_cli_version():
    cmd = [sys.executable, "-m", "saxs_toolbox", "--version"]
    assert subprocess.check_output(cmd).decode().strip() == __version__


def test_no_command_prints_help(capsys: pytest.CaptureFixture[str]):
    main([])
    out = capsys.readouterr().out
    assert "b21-it-sidecar" in out
    assert "b21-reduce" in out


def test_b21_it_sidecar_dispatch(capsys: pytest.CaptureFixture[str]):
    with mock.patch(
        "saxs_toolbox.b21.it_sidecar.write_it_sidecar", return_value=(1, 21, 1, 1)
    ) as write:
        main(["b21-it-sidecar", "raw.nxs", "it.h5"])

    write.assert_called_once_with(Path("raw.nxs"), Path("it.h5"), overwrite=False)
    assert "(1, 21, 1, 1)" in capsys.readouterr().out


def test_b21_it_sidecar_overwrite_flag():
    with mock.patch(
        "saxs_toolbox.b21.it_sidecar.write_it_sidecar", return_value=(1, 1, 1, 1)
    ) as write:
        main(["b21-it-sidecar", "raw.nxs", "it.h5", "--overwrite"])

    assert write.call_args.kwargs == {"overwrite": True}


def test_b21_reduce_dispatch_defaults(capsys: pytest.CaptureFixture[str]):
    with mock.patch(
        "saxs_toolbox.b21.reduce.reduce_run", return_value=Path("/out/o.h5")
    ) as run:
        main(
            [
                "b21-reduce",
                "--nexus",
                "n.nxs",
                "--calibration",
                "c.nxs",
                "--mask",
                "m.nxs",
                "--output",
                "o.h5",
            ]
        )

    run.assert_called_once_with(
        Path("n.nxs"),
        Path("c.nxs"),
        Path("m.nxs"),
        Path("o.h5"),
        constants=None,
        workdir=None,
        overwrite=False,
    )
    assert "/out/o.h5" in capsys.readouterr().out


def test_b21_reduce_dispatch_all_options():
    with mock.patch("saxs_toolbox.b21.reduce.reduce_run") as run:
        main(
            [
                "b21-reduce",
                "--nexus",
                "n.nxs",
                "--calibration",
                "c.nxs",
                "--mask",
                "m.nxs",
                "--output",
                "o.h5",
                "--constants",
                "k.yaml",
                "--workdir",
                "/scratch",
                "--overwrite",
            ]
        )

    assert run.call_args.kwargs == {
        "constants": Path("k.yaml"),
        "workdir": Path("/scratch"),
        "overwrite": True,
    }


@pytest.mark.parametrize("missing", ["--nexus", "--calibration", "--mask", "--output"])
def test_b21_reduce_requires_arguments(missing: str):
    args = {
        "--nexus": "n.nxs",
        "--calibration": "c.nxs",
        "--mask": "m.nxs",
        "--output": "o.h5",
    }
    del args[missing]
    argv = ["b21-reduce"] + [item for pair in args.items() for item in pair]

    with (
        mock.patch("saxs_toolbox.b21.reduce.reduce_run") as run,
        pytest.raises(SystemExit) as excinfo,
    ):
        main(argv)

    assert excinfo.value.code == 2
    run.assert_not_called()
