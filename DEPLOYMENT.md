# Local Deployment

This is a local development/demo configuration, not a hardened production
deployment. Keep the backend bound to loopback unless network exposure has been
formally secured.

## Prerequisites

- Node.js and npm compatible with the lockfile.
- Python 3.11 or 3.12 recommended for the declared backend dependencies.
- UCI source data and hydraulic model artifacts only if hydraulic inference is
  required. These are external files and are not included in the repository.
- Bosch raw data is optional for serving the monitoring UI and required only to
  train the Bosch model.

## Bosch data and model preparation

The official Bosch dataset is at
<https://github.com/boschresearch/CNC_Machining>. Read the upstream README,
confirm CC BY 4.0 attribution and available storage, and obtain it manually.
Do not run a full clone or download until you have checked its size. One
space-conscious way to request only the dataset directory is:

```powershell
git clone --filter=blob:none --sparse `
  https://github.com/boschresearch/CNC_Machining.git `
  D:\datasets\CNC_Machining
git -C D:\datasets\CNC_Machining sparse-checkout set data
```

The selected directory contains `M01`, `M02`, and `M03`, each with `OP00` to
`OP14`, then `good` and `bad` folders of `.h5` recordings. Each recording must
contain `vibration_data` with shape `(samples, 3)` in X, Y, Z order at 2 kHz.
The label is the `good` or `bad` folder name. The training code reads the
dataset in place, so do not copy it into this repository.

Install the declared backend dependencies in an environment on a drive with
sufficient free space. For example, from the repository root:

```powershell
py -3.12 -m venv D:\venvs\cnc-monitor
D:\venvs\cnc-monitor\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

Check PyTorch before training:

```powershell
python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
```

Training is explicit and is not required to start FastAPI:

```powershell
Set-Location backend
python -m ml.train `
  --data-dir D:\datasets\CNC_Machining\data `
  --artifacts-dir D:\cnc-monitoring\artifacts `
  --device auto --batch-size 16 --epochs 12
```

`auto` chooses CUDA when PyTorch reports it available, otherwise CPU. If CUDA
memory is insufficient, retry with `--batch-size 8` or `--device cpu`. A
successful run writes `vibration_cnn1d.pt`, `metrics.json`, and `splits.json`
to the artifact directory and registers the model in the configured SQLite DB.
`metrics.json` contains actual held-out test results and epoch history; do not
copy it from another run or claim metrics until training succeeds. The model
classifies annotated vibration windows, not component faults or remaining
useful life.

## Configure

From the repository root, copy the examples:

```powershell
Copy-Item .env.example .env
Copy-Item backend\.env.example backend\.env
```

The hydraulic defaults are
`D:\hydraulic-condition-monitoring\data\raw\condition+monitoring+of+hydraulic+systems`,
`D:\hydraulic-condition-monitoring\data\processed`, and
`D:\hydraulic-condition-monitoring\artifacts`. They can be overridden with
`UCI_HYDRAULIC_DATA_DIR`, `UCI_HYDRAULIC_PROCESSED_DIR`, and
`UCI_HYDRAULIC_ARTIFACTS_DIR` in `backend/.env`. The backend shows the hydraulic
model as unavailable until valid checkpoint and metadata files are present.

The training pipeline requires its raw data, processed-data, and artifact
directories to be on the `D:` drive; the defaults satisfy this requirement.
Environment-variable and command-line overrides remain subject to these safety
checks. Do not commit the resulting dataset, checkpoint, or metadata. Training
is not required to start the monitoring dashboard.

Keep `CNC_ENABLE_SIMULATOR=false` except for an explicitly labeled synthetic
demo. Set `CNC_CORS_ORIGINS` to the exact frontend origins needed. CORS is not
authentication.

## Start the backend

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API health endpoint is `http://127.0.0.1:8000/api/v1/health`.
The Bosch model is reported unavailable until a valid checkpoint is registered.

## Start the frontend

In another PowerShell terminal from the repository root:

```powershell
npm ci
$env:VITE_USE_MOCK = 'false'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api/v1'
npm run dev
```

For a standalone demo, leave `VITE_USE_MOCK=true`; the UI labels mock data.
Do not treat mock or simulator data as actual machine telemetry. Bosch failure
prediction in the UI is an offline inference on an uploaded dataset recording,
not a live CNC stream. The API upload limit is 100 MB per file.

## Production limitations

The current application has no demonstrated user authentication or
authorization layer. It exposes state-changing application endpoints for
dataset upload, alarm acknowledgement/reset, threshold settings, and optional
simulation; these do not constitute machine-control features, but they must not
be exposed to an untrusted network without access controls. A production
deployment also needs TLS, secure secret management, database backup/restore,
upload retention and resource limits, monitoring, and a supported runtime
matrix. No cloud infrastructure or container configuration is included.

