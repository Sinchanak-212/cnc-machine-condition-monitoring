# CNC Condition Monitor

Frontend dashboard for **"Deep Learning-Based CNC Machine Condition Monitoring and Fault Detection Using Industrial Sensor Data"**.

> **Monitoring Prototype Notice:** This application is a read-only monitoring prototype. It does not control any CNC machine, does not bypass or interact with safety interlocks, and does not claim real PLC connectivity. All alarm evaluation, threshold checks, and deep-learning inference belong to the separate FastAPI backend.

## Quick Start (Frontend Mock Mode)

```bash
npm install
npm run dev
```

The checked-in `.env.example` keeps `VITE_USE_MOCK=true` for a standalone demo,
which routes API calls through `src/mocks/mockApi.ts` and displays the
**FRONTEND MOCK DATA** badge. This workstation's ignored `.env` is configured
for the verified UCI backend at `http://127.0.0.1:8011/api/v1`.

## Connecting the real FastAPI backend

To switch from the frontend mock adapter to a running FastAPI backend without modifying source code:

### 1. Environment variables

Update `.env` (or set environment variables before building):

```env
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_APP_NAME=CNC Condition Monitor
```

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_USE_MOCK` | `true` | Set to `false` to disable `src/mocks/mockApi.ts` and send requests to `VITE_API_BASE_URL`. |
| `VITE_API_BASE_URL` | `http://localhost:8000/api/v1` | Base URL for all FastAPI endpoints (ISO-8601 UTC timestamps expected). |
| `VITE_APP_NAME` | `CNC Condition Monitor` | Configurable application title displayed in the sidebar and document title. |

### 2. CORS requirement

The FastAPI backend must allow cross-origin requests from the Vite dev server (typically `http://localhost:5173`) or your production frontend origin via `CORSMiddleware`:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
```

### 3. Endpoint contract (`/api/v1`)

All responses are validated at runtime with Zod schemas in `src/api/schemas.ts`. Every data-bearing response includes a `source` (`simulated | ingested | uploaded | model | none`), and errors use `{ "error": { "code": string, "message": string, "details"?: any } }`.

- `GET /health` -> `{ status, server_time, demo_mode, simulator_running, model_loaded, model_version }`
- `GET /sensors` -> `{ machine_id, items: [...] }`
- `GET /sensors/current` -> `{ machine_id, as_of, source, items: [...] }`
- `GET /sensors/{id}/history?from&to&max_points` -> `{ sensor_id, unit, source, points: [[ts, value]] }`
- `GET /machine/status` -> `{ machine_id, as_of, data_source, overall, counts, subsystems, discrete_signals, note }`
- `GET /thresholds` & `PUT /thresholds/{sensor_id}`
- `GET /alarms/active` & `GET /alarms/history?from&to&code&severity&acknowledged&reset&page&page_size`
- `POST /alarms/{id}/acknowledge` & `POST /alarms/{id}/reset` (returns `409` with `ALARM_CONDITION_ACTIVE` or `ALARM_NOT_ACKNOWLEDGED` when reset is blocked)
- `GET /events?limit&type`
- `GET /troubleshooting?alarm_code`
- `POST /datasets/upload` (multipart) & `GET /datasets`
- `GET /model/status`, `POST /inference/run` (returns `503 MODEL_UNAVAILABLE` if no model is registered), `GET /metrics`
- `GET /simulator/status` & `POST /simulator/scenario` (optional; simulator panel appears only when `GET /simulator/status` succeeds)

### Optional synthetic dashboard simulation

The backend simulator is disabled by default. For local dashboard demonstrations,
set `CNC_ENABLE_SIMULATOR=true` in `backend/.env` and restart FastAPI. It generates
changing synthetic readings for the seeded CNC sensors and sends them through the
existing history, machine-status, and rule-based alarm pipeline. The UI labels
these readings and alarms as simulated; they are not Bosch recordings, historical
machine telemetry, or live PLC data. Leave the setting disabled when only actual
ingested readings should be displayed.

## UCI hydraulic condition model

The Deep Learning Analytics page uses a separate UCI model and does not replace
the Bosch CNC vibration endpoints or the rule-based alarm pipeline. The hydraulic
model predicts cooler condition, valve condition, internal pump leakage, and
accumulator pressure. The UCI stability flag is retained as metadata and is not
a prediction target.

### Phase 9 gradient-boosting experiment

The experiment-only gradient evaluator accepts explicit data and output paths:

```powershell
Set-Location 'C:\Users\DELL\cnc-machine-condition-monitoring\backend'
python -m ml.evaluate_hydraulic_gradient_boosting `
  --processed-path '\\wsl.localhost\Ubuntu-24.04\home\dell\hydraulic-transfer\uci_hydraulic_features.npz' `
  --profile-path '\\wsl.localhost\Ubuntu-24.04\home\dell\hydraulic-transfer\profile.txt' `
  --baseline-report '\\wsl.localhost\Ubuntu-24.04\home\dell\hydraulic-transfer\chronological_report.json' `
  --output-root 'C:\Users\DELL\cnc-machine-condition-monitoring\experiments\gradient_boosting' `
  --preflight-only
```

Remove `--preflight-only` only for an approved test-set evaluation. The candidate
uses independent `HistGradientBoostingClassifier` models, training-only scaling,
validation-only model selection, and timestamped experiment output. It does not
update production hydraulic checkpoints or backend model selection.

The default dataset, processed-feature, and model artifact paths are on D::

```text
D:\hydraulic-condition-monitoring\data\raw\condition+monitoring+of+hydraulic+systems
D:\hydraulic-condition-monitoring\data\processed
D:\hydraulic-condition-monitoring\artifacts
```

Train the real model from the repository's backend directory after installing
`backend/requirements.txt`:

```powershell
Set-Location 'C:\Users\User\deep learning\backend'
python -m ml.train_hydraulic
```

Training writes the scaler, class mapping, split audit, evaluation metrics, and
checkpoint to those D: paths. It refuses to save processed data or model
artifacts outside D:. the chronological profile has long component-condition
blocks, so an all-chronological holdout cannot represent every target class in
validation and test. The hydraulic splitter therefore assigns contiguous
50-cycle groups to stratified folds, purges two cycles on each side of a
cross-split boundary, and requires every class in all three partitions.

Hydraulic API endpoints:

- `GET /hydraulic/model/status`
- `GET /hydraulic/metrics`
- `POST /hydraulic/inference` with `{}` for a held-out test cycle, a test
  `cycle_index`, or a feature vector of the model's exact feature dimension.

Start the backend and connect the frontend to live FastAPI endpoints:

```powershell
Set-Location 'C:\Users\User\deep learning\backend'
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8011
```

In another PowerShell terminal:

```powershell
Set-Location 'C:\Users\User\deep learning'
$env:VITE_USE_MOCK = 'false'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8011/api/v1'
npm run dev
```

