# CNC Condition Monitor

Frontend dashboard for **"Deep Learning-Based CNC Machine Condition Monitoring and Fault Detection Using Industrial Sensor Data"**.

> **Monitoring Prototype Notice:** This application is a read-only monitoring prototype. It does not control any CNC machine, does not bypass or interact with safety interlocks, and does not claim real PLC connectivity. All alarm evaluation, threshold checks, and deep-learning inference belong to the separate FastAPI backend.

## Quick Start (Frontend Mock Mode)

```bash
npm install
npm run dev
```

By default `.env` enables `VITE_USE_MOCK=true`, which routes API calls through `src/mocks/mockApi.ts` and displays the **FRONTEND MOCK DATA** badge across the UI.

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

