# Frontend / FastAPI Integration Report

## Result

The React app has a real FastAPI adapter, but it does not use it by default:
`.env.example` sets `VITE_USE_MOCK=true`. Set it to `false` and configure
`VITE_API_BASE_URL` to use the real API. No FastAPI server responded at
`127.0.0.1:8000` or `127.0.0.1:8011` during the prior audit. This completion
pass verified the frontend calls against the repository's FastAPI routers and
Pydantic response schemas; runtime HTTP integration remains unverified.

## Main user-facing features

| Feature | Frontend calls | Backend route / contract | Assessment |
| --- | --- | --- | --- |
| Dashboard overview | `GET /machine/status` | `GET /api/v1/machine/status`; machine ID, overall status, counts, source, timestamp, and note align with the Zod schema. | Integrated when real mode is enabled. No-data is an expected backend state. |
| Machine monitoring | `GET /sensors`, `GET /sensors/current`, `GET /sensors/{sensor_id}/history` with `from`, `to`, `max_points` | Matching `/api/v1` routes and response fields. History validates max points and returns timestamp/value pairs. | Integrated when real mode is enabled. Actual telemetry still needs an external producer or the optional simulator. |
| Active alarms | `GET /alarms/active` | `GET /api/v1/alarms/active`; alarm items and count match the frontend Zod schema. | Integrated when real mode is enabled; UI displays current records with their source. |
| Bosch Deep Learning Analytics | `GET /model/status`, `GET /metrics`, `GET /datasets`, `POST /inference/run` | Matches the Bosch `/api/v1` routes and response schemas. Evaluation data includes aggregate metrics, confusion matrix, per-class results, and optional training history. | Available at `/analytics`. Metrics are rendered only when the backend returns `available: true`; mock mode reports them unavailable. No checkpoint or Bosch evaluation metrics are present in this checkout. |
| Bosch failure prediction | `GET /model/status`, `GET /datasets`, `POST /datasets/upload`, `POST /inference/run` | Matches `/api/v1` Bosch routes and schemas. Inference uses a dataset ID and sample offset; output contains label and class probability scores. | Available at `/failure-prediction`. Requires a valid registered Bosch checkpoint and uploaded compatible recording. Not live-stream inference. No checkpoint is present in this checkout, so the real API should report unavailable. |
| UCI Hydraulic supporting experiment | `GET /hydraulic/model/status`, `GET /hydraulic/metrics`, `POST /hydraulic/inference` | Matching `/api/v1/hydraulic/...` routes and request/response fields. | Kept separate from Bosch at `/hydraulic-experiment`. Operates on a held-out UCI test cycle, not Bosch or live CNC readings. |

## Other frontend API calls

The real adapter also defines these methods and matching backend routes:

- Health: `GET /health`
- Thresholds: `GET /thresholds`, `PUT /thresholds/{sensor_id}`
- Alarms: `GET /alarms/active`, `GET /alarms/history`, `POST /alarms/{alarm_id}/acknowledge`, `POST /alarms/{alarm_id}/reset`
- Events and guidance: `GET /events`, `GET /troubleshooting`
- Dataset/Bosch workflow: `GET /datasets`, `POST /datasets/upload`, `GET /model/status`, `GET /metrics`, `POST /inference/run`
- Hydraulic evaluation: `GET /hydraulic/metrics`
- Optional simulator: `GET /simulator/status`, `POST /simulator/scenario`

The original multi-page navigation has been restored. Bosch Deep Learning
Analytics, Bosch failure prediction, and the UCI Hydraulic experiment have
separate pages and endpoints. Bosch analytics displays backend evaluation
results only when available; the failure-prediction page requires an uploaded
compatible dataset and registered checkpoint.

## Mock-only, partial, and missing connections

- **Mock-only mode:** `src/api/index.ts` selects the local synthetic adapter
  unless `VITE_USE_MOCK=false`. Mock readings and trends are generated in the
  browser; Bosch and Hydraulic inference report unavailable. The UI indicates
  when mock mode is active and does not present mock predictions as real model
  output.
- **Optional simulated mode:** the FastAPI simulator has real routes but is
  disabled by default; mock mode also supplies its own simulator. Neither is
  actual machine telemetry.
- **Missing live sensor source:** the frontend has no UI/API client method for
  `POST /ingest/readings`. Real monitoring requires a separate authorized
  producer to post telemetry. The app makes no direct PLC connection.
- **Model availability:** endpoint wiring exists, but checkpoints, processed
  data, and model provenance/runtime availability were not verified.
- **Bosch inference constraints:** selected windows must match checkpoint
  channels and sampling rate, and non-finite samples are rejected. The maximum
  softmax score shown as a model score is not calibrated confidence.

## Configuration and states

- The API base URL defaults to `http://localhost:8000/api/v1` and can be
  overridden with `VITE_API_BASE_URL`.
- The FastAPI default CORS origins and `backend/.env.example` include localhost
  and loopback on port 5173. Vite is pinned to port 5173 with `strictPort` so it
  will not silently choose an origin the example CORS configuration excludes.
- JSON responses are validated with Zod; errors are normalized by the API
  client. Overview, sensor monitoring, and Bosch prediction retain loading,
  retryable error, empty/no-data, and model-unavailable states.
- The frontend production build passed, and browser smoke checks rendered the
  primary routes in mock mode. These do not verify live network behavior. The
  backend test suite passed under Python 3.10, but the repository `.venv` is
  unsuitable for validation and real model artifacts remain unverified; see
  [PRODUCTION_READINESS.md](./PRODUCTION_READINESS.md).

