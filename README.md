# Bosch CNC Machine Condition Monitoring

An academic, read-only CNC condition-monitoring prototype built around the
Bosch CNC Machining vibration dataset. The primary deep-learning task is
recording-window classification (`good` vs `bad` vibration). The UCI Hydraulic
Condition Monitoring dataset is a separate supporting experiment; its sensors,
targets, model outputs, and metrics are never combined with Bosch results.

The application does not connect to a PLC, control machinery, or bypass safety
interlocks. Dataset predictions are not live machine predictions.

## Architecture

- **React 18 / Vite** dashboard with explicit mock-data indicators and a FastAPI
  adapter.
- **FastAPI** monitoring, alarm, dataset upload, Bosch inference, and separate
  UCI hydraulic endpoints.
- **PyTorch 1D residual CNN** for three-axis acceleration windows.
- **SQLite** for monitoring records, uploaded datasets, and model registration.
- Optional synthetic telemetry simulator, disabled by default.

## Dashboard preview

![CNC monitoring dashboard in explicitly labelled frontend mock mode](screenshots/dashboard-mock.png)

This screenshot shows synthetic demo readings only. It is not live machine
telemetry or a Bosch model prediction.

## Bosch dataset and provenance

Raw data is not included or downloaded by this project. Obtain the data from
the [official Bosch CNC_Machining repository](https://github.com/boschresearch/CNC_Machining)
and review its terms before use. The official README describes real vibration
recordings from three brownfield CNC milling machines (M01–M03), fifteen
processes per machine (OP00–OP14), six timeframes, and a tri-axial Bosch CISS
accelerometer sampled at 2 kHz. The public HDF5 key is `vibration_data`, with
shape `(samples, 3)` and channels X, Y, Z. The `good` and `bad` labels are
provided by the corresponding directory names, not inferred from sensor values.

Expected layout:

```text
data/
  M01/
    OP00/
      good/*.h5
      bad/*.h5
  M02/...
  M03/...
```

The dataset is licensed CC BY 4.0 according to the official repository. Cite:

> Tnani, M.-A., Feil, M., & Diepold, K. (2022). “Smart Data Collection System
> for Brownfield CNC Milling Machines: A New Benchmark Dataset for Data-Driven
> Machine Monitoring.” *Procedia CIRP*, 107, 131–136.
> [https://doi.org/10.1016/j.procir.2022.04.022](https://doi.org/10.1016/j.procir.2022.04.022)

Do not clone or extract the dataset until you have checked its storage
requirements. Keep it outside Git and point the training command at its existing
location; do not make a second copy in this repository.

## Bosch training and evaluation

The repository already contains an end-to-end pipeline:

1. Recursively validates HDF5 recordings and reads labels from `good`/`bad`
   folders.
2. Splits by recording before creating windows, so overlapping windows from one
   recording cannot cross train/validation/test partitions.
3. Detrends and standardizes tri-axial windows using channel statistics from
   training recordings only. Non-finite training samples are replaced with zero
   during preprocessing.
4. Trains a 1D residual CNN with inverse-frequency weights calculated from
   training windows. Validation macro-F1 selects the saved checkpoint.
5. Evaluates the selected checkpoint once on the held-out test recordings.
   Accuracy, macro precision/recall/F1, confusion matrix, per-class scores, and
   epoch loss/accuracy history are saved as actual run outputs.

On Windows, after installing the dependencies described in
[DEPLOYMENT.md](./DEPLOYMENT.md), run from the `backend` directory:

```powershell
python -m ml.train --data-dir "D:\datasets\CNC_Machining\data" `
  --artifacts-dir "D:\cnc-monitoring\artifacts" `
  --device auto --batch-size 16 --epochs 12
```

`--device auto` uses CUDA when available and otherwise CPU. If CUDA runs out of
memory, retry with a smaller batch (for example `--batch-size 8`) or
`--device cpu`. Training is not run automatically by the app. A successful run
creates `vibration_cnn1d.pt`, `metrics.json`, and `splits.json` in the chosen
artifact directory and registers the model in the configured SQLite database.
The split manifest records relative recording paths and the seed.

**No Bosch training or test evaluation has been performed for this checkout**:
the Bosch raw dataset and trained Bosch artifacts are absent locally. Therefore
there are no project-specific Bosch metrics to report, and the backend reports
the Bosch model as unavailable until you train/register a valid checkpoint.

## Run the application

Follow [DEPLOYMENT.md](./DEPLOYMENT.md) for a complete Windows setup. In brief,
start the backend from `backend`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then start the frontend from the repository root with real API mode enabled:

```powershell
$env:VITE_USE_MOCK = 'false'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api/v1'
npm run dev
```

The main dashboard presents machine state, active alarms, essential sensor
readings/trends, and Bosch predictions from uploaded recordings. The prediction
page displays no prediction when the backend model is absent. Uploads are
offline datasets, not current machine telemetry. Mock mode is clearly labelled
and does not provide Bosch predictions.

The original Deep Learning Analytics page is available at `/analytics` and
shows Bosch evaluation metrics, confusion matrix, per-class performance, and
training history only when real results are returned by the backend. Bosch
failure prediction is at `/failure-prediction`; the separate UCI Hydraulic
experiment is at `/hydraulic-experiment`.

## API paths

- Monitoring: `/api/v1/health`, `/machine/status`, `/sensors`,
  `/sensors/current`, `/sensors/{sensor_id}/history`, `/alarms/active`.
- Bosch dataset/model: `/datasets`, `/datasets/upload`, `/model/status`,
  `/inference/run`, `/metrics`.
- Separate Hydraulic experiment: `/hydraulic/model/status`,
  `/hydraulic/metrics`, `/hydraulic/inference`.

The model classifies a selected window from an uploaded compatible recording.
The returned maximum softmax score is not calibrated as a real-world fault
probability. Bosch labels describe the source dataset’s normal/anomalous
vibration labels; they do not prove a specific component failure or remaining
useful life.

## UCI Hydraulic supporting experiment

The UCI hydraulic pipeline is kept separate from Bosch. It uses its own raw and
processed data, four hydraulic condition targets, model artifacts, API routes,
and evaluation protocols. The Phase 9 chronological gradient-boosting model is
experimental and is not the production selection. See [RESEARCH.md](./RESEARCH.md)
and [PHASE9_PHASE10_STATUS.md](./PHASE9_PHASE10_STATUS.md) for the recorded
results and limitations.

## Status and limitations

- No Bosch dataset, trained checkpoint, or Bosch evaluation metrics are bundled.
- Evaluation is limited to recording-level splits from one dataset; it does not
  establish generalization to independent CNC machines or live operations.
- Telemetry requires an external authorized producer or the explicitly enabled
  synthetic simulator. There is no PLC integration.
- Authentication, authorization, TLS, production backup/restore, and operational
  monitoring are not implemented or validated.

See [PLAN.md](./PLAN.md), [PRODUCTION_READINESS.md](./PRODUCTION_READINESS.md),
and [INTEGRATION_REPORT.md](./INTEGRATION_REPORT.md) for verified progress and
remaining work.
