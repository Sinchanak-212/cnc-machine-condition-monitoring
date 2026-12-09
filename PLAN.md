# Project Completion Plan

## Current assessment

The Bosch CNN training and serving paths exist, but this checkout has no Bosch
dataset or trained Bosch artifact. Bosch is the primary project; the UCI
hydraulic model and Phase 9 candidate remain separate supporting research. The
application is a local read-only prototype, not a production or safety system.

## Completion status

| Area | Status | Evidence / remaining work |
| --- | --- | --- |
| Repository audit | Complete | Existing worktree and docs reviewed; official Bosch repository README and loader confirmed HDF5 key, shape, labels, axes, frequency, provenance, and license. No local Bosch data/artifacts found. |
| Bosch data preparation | Implemented, data unavailable | Existing discovery/preprocessing retained; window indexing/loading is now bounded-memory. Training records a relative recording split manifest. Dataset acquisition remains manual. |
| Bosch model training | Implemented, not run | Existing 1D residual CNN, training-only normalization, weighted loss, validation macro-F1 selection, and held-out test evaluation retained. Seeded data loader and CPU/CUDA selection are explicit. No Bosch metric is available until the real dataset is supplied. |
| Bosch serving | Implemented and tested | Lazy, fingerprinted checkpoint reuse; invalid checkpoint/registry mismatch reports unavailable; selected windows reject wrong channel order, sample rate, and non-finite data. Focused Bosch tests and the backend suite passed. |
| React dashboard | Implemented and built | Original multi-page layout/navigation restored. Bosch analytics displays only backend evaluation results when available; Bosch upload/inference and UCI Hydraulic remain separate pages. Production build and mock-mode route checks passed; live API behavior remains unverified. |
| UCI experiment | Preserved | Existing baseline and Phase 9 chronological report retained; the gradient-boosting candidate remains experimental. |
| Deployment/security | Incomplete | Local instructions updated. Authentication, authorization, TLS, backups, audit/operations, and real-machine validation are not present. |
| Documentation | Updated | README, plan, research, deployment, production readiness, and integration report describe verified facts and current blockers. |

## Remaining work

1. Obtain the Bosch dataset manually from the official source after checking
   license and storage requirements; do not put it in Git.
2. Validate the API and model artifacts using the intended deployment runtime.
   The backend suite passed under Python 3.10, but the repository `.venv` is
   still unusable for this validation (missing FastAPI and a PyTorch DLL error).
3. Run training once on the real Bosch data only when explicitly ready. Review
   the generated split manifest, metrics, and artifact compatibility; do not
   present test metrics as results until the run actually completes.
4. Validate on independent machines/time periods before claiming generalization
   or predictive-maintenance capability.
5. Before network deployment, implement access control, TLS, backup/restore,
   resource limits, monitoring, and operational ownership.

Validation completed: 11 focused Bosch tests and the full backend suite (52
passed); the frontend production build passed with a non-blocking bundle-size
warning. Mock-mode browser checks covered the primary routes. No training,
dataset download, live backend browser integration, or model evaluation was
performed.

