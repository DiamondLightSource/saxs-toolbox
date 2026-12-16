"""Interface for ``python -m saxs_toolbox``."""

from argparse import ArgumentParser, Namespace
from collections.abc import Sequence
from pathlib import Path

from . import __version__

__all__ = ["main"]


def _b21_it_sidecar(args: Namespace) -> None:
    from .b21.it_sidecar import write_it_sidecar

    shape = write_it_sidecar(args.nexus, args.output, overwrite=args.overwrite)
    print(f"Wrote It sidecar {args.output} with shape {shape}")


def _b21_reduce(args: Namespace) -> None:
    from .b21.reduce import reduce_run

    output = reduce_run(
        args.nexus,
        args.calibration,
        args.mask,
        args.output,
        constants=args.constants,
        workdir=args.workdir,
        overwrite=args.overwrite,
    )
    print(f"Wrote reduced data to {output}")


def _build_parser() -> ArgumentParser:
    parser = ArgumentParser(prog="saxs-toolbox")
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=__version__,
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    sidecar = subparsers.add_parser(
        "b21-it-sidecar",
        help="Write the B21 It normalization sidecar for one raw NeXus file.",
    )
    sidecar.add_argument("nexus", type=Path, help="Raw GDA NeXus file (.nxs).")
    sidecar.add_argument("output", type=Path, help="Sidecar HDF5 file to write.")
    sidecar.add_argument(
        "--overwrite", action="store_true", help="Replace an existing output file."
    )
    sidecar.set_defaults(func=_b21_it_sidecar)

    reduce = subparsers.add_parser(
        "b21-reduce",
        help="Run the validated B21 MoDaCor reduction on one raw NeXus file.",
    )
    reduce.add_argument(
        "--nexus", type=Path, required=True, help="Raw GDA NeXus file (.nxs)."
    )
    reduce.add_argument(
        "--calibration", type=Path, required=True, help="Calibration NeXus file."
    )
    reduce.add_argument("--mask", type=Path, required=True, help="Mask NeXus file.")
    reduce.add_argument(
        "--output", type=Path, required=True, help="Reduced HDF5 file to write."
    )
    reduce.add_argument(
        "--constants",
        type=Path,
        default=None,
        help="Constants YAML (default: the packaged B21_DAWN_constants.yaml).",
    )
    reduce.add_argument(
        "--workdir",
        type=Path,
        default=None,
        help="Directory for the temporary It sidecar (default: system temp).",
    )
    reduce.add_argument(
        "--overwrite", action="store_true", help="Replace an existing output file."
    )
    reduce.set_defaults(func=_b21_reduce)

    return parser


def main(args: Sequence[str] | None = None) -> None:
    """Argument parser for the CLI."""
    parser = _build_parser()
    parsed = parser.parse_args(args)
    if parsed.command is None:
        parser.print_help()
        return
    parsed.func(parsed)


if __name__ == "__main__":
    main()
