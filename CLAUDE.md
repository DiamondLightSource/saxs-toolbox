# saxs-toolbox

A generic, expandable set of small-angle X-ray scattering (SAXS) tools for Diamond Light Source, shipped as a Python package and a container image. It is not tied to one beamline or one reduction library. The B21 MoDaCor reduction is the first tool in it. See `../CLAUDE.md` for the B21 deployment project and its checklist.

## Commands
- Tests: `uv run tox -e tests`
- Lint: `uv run tox -e pre-commit,type-checking`
- Image: `docker build -t saxs-toolbox .` (`ENTRYPOINT ["saxs-toolbox"]`)

## Requirements
- Python ≥3.12.

## Conventions
- Keep top-level code and docs (the README, the package description, `saxs_toolbox/__main__.py`) generic. Do not present any one beamline or library as the package's purpose.
- Put beamline- or library-specific code in its own subpackage, for example `src/saxs_toolbox/b21/`.
- CLI: one `saxs-toolbox` entry point. Each tool adds subcommands, prefixed by its area (for example `b21-reduce`). Import tool modules lazily inside the subcommand handlers, so that `saxs-toolbox --version` and other tools do not pull in heavy dependencies.
- Data files (pipelines, constants) ship as package data and are loaded with `importlib.resources`. Add new globs to `[tool.setuptools.package-data]` in `pyproject.toml`.
- Tests live in `tests/`, named after the module they cover. Unit tests use small synthetic data. Tests that need real beamline data must be marked `integration` and skip if the data is absent.

## Tools

### B21 basic reduction (MoDaCor)

Files:
- `src/saxs_toolbox/pipelines/B21_basic_reduction.yaml`: an exact copy of `MoDaCor-examples/DLS/B21/pipelines/B21_DAWN_crosscheck.yaml`; only the header comments differ. Do not change its steps without re-validating against DAWN (see `reduction.md` in the examples repo).
- `src/saxs_toolbox/config/B21_DAWN_constants.yaml`: the default `defaults` source.
- `src/saxs_toolbox/b21/it_sidecar.py`: writes `/modacor/normalization/It` with shape `(1, n, 1, 1)` and units `count`.
- `src/saxs_toolbox/b21/reduce.py`: writes the sidecar, then runs `modacor run`.
- CLI: `saxs-toolbox b21-it-sidecar` and `saxs-toolbox b21-reduce`.

Requirements:
- MoDaCor must include `FramewiseIndexedAverager`, which is not in PyPI 1.17.1. `[tool.uv.sources]` points at the local fork checkout `../modacor/MoDaCor` (`csbrasnett/MoDaCor`, branch `csb-b21-local`). This is intentional: the package is currently used only for local testing, with no deployment planned soon. Before any release, pin it to a pushed commit of the fork or to an upstream release. Until then, expect CI and the Docker build to fail on this path, and don't change it unless asked.

Testing:
- There is no integration test yet, on purpose. The user has not decided which dataset should be the reference. Do not add one until a dataset is chosen.
- `hdf5plugin` is needed to read the Eiger data.

#### TODO: chunked processing
The current path uses a plain `modacor run`. That loads the whole stack `(1, 21, 2167, 2070)` and several float64 arrays of the same size, so memory grows with the number of frames. `modacor run` has no chunk options; `run_pipeline_job` accepts `chunk_spec`, but the CLI never passes one.

To add chunking, take the approach used in `MoDaCor-examples/DLS/B21/b21_helpers.py` and `DLS/I22/i22_helpers.py::build_complete_plan`:
- Start a `LocalRuntimeServer` and its client, and register the `hdf` sources.
- Build a `ProvisionalChunkPlan`:
  - driver `sample::/entry1/instrument/detector/data`
  - `rank_of_data: 2`
  - `ChunkAxisRule(axis=1, chunk_size=N)`
  - the It sidecar bound with `ChunkSourceBinding(role="aligned")`. It has the same rank as the driver, which is required.
- Write to an `hdf_chunked` sink, then `finalize`.

After adding it, re-validate against the non-chunked output.
