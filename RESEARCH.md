# Architecture and Model Research

## Application architecture

- React 18/Vite frontend with mock and FastAPI adapters.
- FastAPI backend with monitoring, alarms, datasets, Bosch vibration inference,
  and separately routed UCI hydraulic inference.
- SQLite persistence and an optional synthetic telemetry simulator.
- The repository describes the application as read-only with no real PLC
  connectivity. The simulator is synthetic and disabled by default.
- Bosch vibration inference (`/model/status`, `/inference/run`) and UCI
  hydraulic inference (`/hydraulic/...`) use separate routes, artifacts, and
  model code. This work did not change Bosch model selection.

## UCI hydraulic data and model

The UCI dataset contains 2,205 cycles, 17 sensor streams, and four component
targets. The cycle feature extractor calculates eight statistics per sensor,
producing 136 named features. The stable feature order is the sequence of sensor
specifications, each expanded in the order `mean, std, min, max, median, rms,
ptp, skew`. Model metadata and processed feature archives are now checked
against this exact ordering.

The four model outputs are cooler condition, valve condition, internal pump
leakage, and accumulator pressure. The stability flag remains metadata, not a
prediction target. Training uses train-only StandardScaler statistics and
explicit original-value-to-class mappings. The production MLP's grouped split
is separate from Phase 9's chronological split; the evaluation protocols must
not be conflated.

The hydraulic API restricts dataset-cycle inference to the saved test indices.
Feature vectors are checked for dimension and finite values. Since the vector
request contains no feature-name field, the server can validate model metadata
ordering but cannot determine whether a caller manually supplied values in a
different order; callers must follow `input_spec.feature_names`.

## Phase 9 experimental evidence

The checked-in experiment is
`experiments/gradient_boosting/run_20261207T180349398400Z`. It uses a strict
chronological 70/15/15 partition with two-cycle purges at boundaries:

- Training: cycles 0–1541 (1,542 rows)
- Validation: cycles 1546–1871 (326 rows)
- Test: cycles 1876–2204 (329 rows)
- Excluded: 8 rows
- Features: 136

The candidate uses one `HistGradientBoostingClassifier` per target, training-only
scaling, and validation-only selection from a fixed four-item grid. The held-out
test set was evaluated once. Metrics below are from the committed
`consolidated_results.json`; F1 is supported-class macro F1 where stated.

| Target | Baseline accuracy | Candidate accuracy | Baseline supported macro F1 | Candidate supported macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Cooler | 100.00% | 100.00% | 100.00% | 100.00% |
| Valve | 22.19% | 89.36% | 9.08% | 86.83% |
| Internal pump leakage | 46.20% | 79.64% | 21.07% | 72.17% |
| Accumulator pressure | 0.00% | 43.16% | 0.00% | 20.10% |

These results do not approve the candidate for serving:

- The baseline is a recovered report, not a rerun of the original checkpoint.
- Cooler test data contains only class 100; classes 3 and 20 have no test
  support. Its 100% accuracy is not evidence for those unavailable classes.
- Accumulator class 130 has no true test support. The candidate also made no
  predictions for classes 100, 115, or 130. Full-taxonomy macro F1 is therefore
  unavailable for this target.
- The chronological holdout is one split from one dataset, not validation on
  independent machines, operating environments, or wall-clock periods.
- Class imbalance and long condition blocks limit generalization evidence.

Decision: retain the existing baseline and keep Phase 9 gradient boosting
experimental. No performance claim beyond the recorded split is made here.

## Serving and operational decisions

- The hydraulic model is loaded lazily and reused while its configured
  checkpoint/metadata paths and file fingerprints remain unchanged.
- Cache failures are not retained; successful cache entries are invalidated on
  path or file-stat changes.
- Missing/invalid model files remain an unavailable-model condition using the
  existing status and API error contract.
- Private data and local artifact paths are not required to be in the
  repository. The model and processed archive are not committed.
- No PLC, machine-control, safety-interlock, or Bosch pipeline changes were
  introduced.

## Bosch primary dataset and model

The official
[Bosch CNC_Machining repository](https://github.com/boschresearch/CNC_Machining)
README and `utils/data_loader_utils.py` were checked for this completion pass.
The source reports a real brownfield CNC milling dataset from three machines
(M01–M03), fifteen processes per machine (OP00–OP14), six timeframes, and a
tri-axial Bosch CISS accelerometer sampled at 2 kHz. Files are organized as
`data/<machine>/<process>/<good|bad>/*.h5`; the dataset key is
`vibration_data`, shaped `(samples, 3)` in X, Y, Z order. The folder label is
the binary target. Source publication:

> Tnani, M.-A., Feil, M., & Diepold, K. (2022). “Smart Data Collection System
> for Brownfield CNC Milling Machines: A New Benchmark Dataset for Data-Driven
> Machine Monitoring.” *Procedia CIRP*, 107, 131–136.
> [doi:10.1016/j.procir.2022.04.022](https://doi.org/10.1016/j.procir.2022.04.022)

The official repository states that the dataset is CC BY 4.0. Review its
current terms and cite the source when using the recordings. No Bosch raw data
or trained Bosch checkpoint was found in the repository checkout; no data was
downloaded and no training or Bosch evaluation was run.

The existing Bosch model is a 1D residual CNN over 3-channel windows. Its
pipeline splits whole recordings before generating overlapping windows, applies
per-window DC detrending and training-only channel normalization, weights
classes using training-window counts, selects a checkpoint by validation
macro-F1, and evaluates that checkpoint on the held-out test recordings.
Preprocessing and model metadata are stored with the checkpoint; metrics
include accuracy, macro precision/recall/F1, confusion matrix, per-class
precision/recall/F1/support, and epoch loss/accuracy history. A seeded split
manifest of relative recording paths is saved alongside training artifacts.
The window dataset now reads HDF5 slices lazily and keeps a bounded file-handle
cache instead of loading every split into memory.

No Bosch metric is reported because no actual model training occurred. Even
after a real run, a random recording-level split from this dataset alone will
not demonstrate independent-machine or future-time generalization. `good` and
`bad` labels indicate the dataset's annotated vibration state; they are not
component-fault labels, remaining-useful-life targets, or evidence of
actionable predictive maintenance. The inference softmax score is uncalibrated.

## Bosch/Hydraulic separation

Bosch acceleration channels, `good`/`bad` labels, model artifacts, inference
outputs, and metrics are separate from the UCI hydraulic sensor statistics,
component targets, MLP evaluation split, and Phase 9 chronological split.
Neither dataset is used as evidence for the other's model.

