# Phase 9 and Phase 10 Status

## Project objective

Maintain the read-only CNC condition-monitoring prototype, preserve Bosch and UCI
pipelines as separate functions, improve chronological hydraulic target
generalization, and verify the existing application where the environment permits.

## Architecture

- React/Vite frontend with mock and FastAPI adapters
- FastAPI monitoring, alarm, dataset, Bosch, and UCI hydraulic routes
- SQLite persistence and optional synthetic telemetry
- UCI hydraulic feature archive with 17 sensors and 8 statistics per sensor
- Independent gradient-boosting candidate models outside production paths

## Dataset and methodology

The recovered archive contains 2,205 cycles and 136 derived features. Targets
come from `profile.txt`; stability is metadata only. A strict chronological
partition uses cycles 0-1541 for training, 1546-1871 for validation,
1876-2204 for testing, and purges cycles 1542-1545 and 1872-1875.

Each target uses a separate StandardScaler and
`HistGradientBoostingClassifier`. The scaler and balanced class weight are fitted
from training data. A fixed four-item grid is selected using validation macro F1.
The test partition is used once.

## Phase 9 candidate result

Run:
`experiments/gradient_boosting/run_20261207T180349398400Z`

The candidate used the exact chronological partition:

- Train: 1,542 cycles
- Validation: 326 cycles
- Test: 329 cycles
- Excluded purge cycles: 8
- Features: 136

The test set was evaluated once after validation-only hyperparameter selection.
Unsupported test classes are not counted as demonstrated generalization.

| Target | Baseline accuracy | Candidate accuracy | Baseline supported macro F1 | Candidate supported macro F1 |
|---|---:|---:|---:|---:|
| Cooler | 100.00% | 100.00% | 100.00% | 100.00% |
| Valve | 22.19% | 89.36% | 9.08% | 86.83% |
| Pump | 46.20% | 79.64% | 21.07% | 72.17% |
| Accumulator | 0.00% | 43.16% | 0.00% | 20.10% |

The candidate improved valve, pump, and accumulator accuracy and supported macro
F1. Cooler remained unchanged. Accumulator class `130` remains absent from the
chronological test partition, and the candidate never predicted accumulator
classes `100`, `115`, or `130` in that test.

Recommendation: keep this as an experimental candidate. It has measured evidence
against the report-only chronological baseline, but the original chronological
checkpoint and metadata are missing, so it is not approved for production
integration.

## Limitations

- The comparison baseline is a recovered JSON report, not a rerun of the original checkpoint.
- Randomized and chronological evaluations are not interchangeable.
- Several fixed classes have no true chronological test support.
- The candidate was tested on one chronological holdout, not independent machines or wall-clock time.

## Phase 10 verification

- Frontend dependencies restored with `npm ci`.
- Frontend production build passed.
- Backend Python files compiled successfully.
- Backend pytest startup is blocked by the Windows Application Control policy blocking SQLAlchemy's `_collections_cy` native DLL.
- Backend startup and API inference remain not fully verified.
- Production hydraulic and Bosch model selection were not modified.
- The read-only monitoring scope was preserved.

## Final deliverable status

Completed:

- Phase 9 preflight and chronological reconstruction
- Candidate model execution and timestamped outputs
- Baseline-versus-candidate metrics
- Frontend build
- Python syntax compilation
- Documentation of limitations and unsupported classes

Incomplete or blocked:

- Backend pytest and API startup verification under Windows Application Control
- Independent verification of the original production hydraulic checkpoint
- Backend integration of the gradient candidate
- Final screenshot/demo capture

The candidate has not been registered in the backend or substituted for any
production checkpoint.
