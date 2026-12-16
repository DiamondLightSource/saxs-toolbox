# saxs-toolbox

This package and container image run the validated B21 MoDaCor reduction. See `../CLAUDE.md` for the overall project and the deployment checklist.

## Commands
- Tests: `uv run tox -e tests`
- Lint: `uv run tox -e pre-commit,type-checking`
- Image: `docker build -t saxs-toolbox .` (`ENTRYPOINT ["saxs-toolbox"]`)

## Layout (target)
- `src/saxs_toolbox/pipelines/B21_basic_reduction.yaml`: an exact copy of `MoDaCor-examples/DLS/B21/pipelines/B21_DAWN_crosscheck.yaml`. Do not change its steps without re-validating against DAWN.
- `src/saxs_toolbox/config/B21_DAWN_constants.yaml`: the default `defaults` source.
- `src/saxs_toolbox/b21/it_sidecar.py`: writes `/modacor/normalization/It` with shape `(1, n, 1, 1)` and units `count`.
- `src/saxs_toolbox/b21/reduce.py`: writes the sidecar, then runs `modacor run`.

## Requirements
- Python ≥3.12.
- MoDaCor must include `FramewiseIndexedAverager`. That means pinning the git fork `csbrasnett/MoDaCor` until upstream releases it.
- `hdf5plugin` is needed to read the Eiger data.

## TODO: chunked processing
The deployed path uses a plain `modacor run`. That loads the whole stack `(1, 21, 2167, 2070)` and several float64 arrays of the same size, so memory grows with the number of frames. `modacor run` has no chunk options; `run_pipeline_job` accepts `chunk_spec`, but the CLI never passes one.

To add chunking, take the approach used in `MoDaCor-examples/DLS/B21/b21_helpers.py` and `DLS/I22/i22_helpers.py::build_complete_plan`:
- Start a `LocalRuntimeServer` and its client, and register the `hdf` sources.
- Build a `ProvisionalChunkPlan`:
  - driver `sample::/entry1/instrument/detector/data`
  - `rank_of_data: 2`
  - `ChunkAxisRule(axis=1, chunk_size=N)`
  - the It sidecar bound with `ChunkSourceBinding(role="aligned")`. It has the same rank as the driver, which is required.
- Write to an `hdf_chunked` sink, then `finalize`.

After adding it, re-validate against the non-chunked output.
