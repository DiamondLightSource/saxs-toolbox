#!/usr/bin/bash

python b21_it_sidecar.py data/example_data.nxs work/it/example_it.h5

modacor run --pipeline reduction.yaml \
  --hdf-source sample=example_data.nxs \
  --hdf-source normalization=work/it/example3_it.h5 \
  --hdf-source calibration=data/processing/calibration_file.nxs \
  --hdf-source mask=data/processing/mask_file.nxs \
  --yaml-source defaults=config/config.yaml \
  --write-hdf work/example/example_data.h5 \
  --write-path /sample/signal/signal \
  --write-path /sample/signal/uncertainties \
  --write-path /sample/Q/signal

