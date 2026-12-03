# NetPulse

NetPulse is a beginner device-monitoring API. It stores devices and alerts in SQLite; it does not contact real devices or use a database server. This is a learning project, not a production monitoring system.

## Setup and run

From this directory, using Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv` interpreter in VS Code. Open http://127.0.0.1:8000/docs for Swagger UI or http://127.0.0.1:8000/openapi.json for the generated contract. Run tests from the project root with `python -m pytest -q`.

If port 8000 is in use, add `--port 8003` and open http://127.0.0.1:8003/docs instead. Run from this project directory: `sqlite:///./netpulse.db` is relative to the current working directory. Tables are created at startup. Devices and alerts survive server restarts; the database file is ignored by Git. Do not delete the database for this lab.

## Swagger walkthrough

Use fresh IDs and adjust counts for existing records. In Swagger, use **Try it out** and **Execute** for each request:

1. `POST /devices`: submit the following JSON and expect HTTP 201.

   ```json
   {
    "device_id": "RTR-401",
     "name": "Branch Router",
     "device_type": "router",
    "ip_address": "192.168.10.41",
     "status": "online"
   }
   ```

2. `POST /devices`: register the second device, also expecting HTTP 201.

   ```json
   {
    "device_id": "SW-402",
     "name": "Floor Switch",
     "device_type": "switch",
    "ip_address": "192.168.10.42",
     "status": "online"
   }
   ```

3. `GET /devices/summary`: counts include existing and newly registered devices.
4. `PATCH /devices/{device_id}/status`: enter `RTR-401` and submit `{ "status": "offline" }`. Run `GET /alerts`: expect one new alert for this device. Repeat the PATCH and GET; no additional alert is created.
5. `GET /devices/RTR-401/probe`: expect `reachable` and `simulated` to be true. The probe does not change the stored status or alerts.
6. Restart Uvicorn, then run `GET /devices`, `GET /alerts`, and `GET /devices/summary`. The saved records remain.

Duplicate IDs return HTTP 409, missing devices return HTTP 404, and invalid input returns HTTP 422. `GET /health` returns `{"status":"ok"}`.

## Tests and examples

```bash
python -m pytest -q
python -m examples.sqlite_crud_demo
python -m examples.async_probe_demo
```

Tests use temporary SQLite databases and never modify the live database. The CRUD demonstration uses a temporary database to create, read, update, and delete a sample device; there is no public delete endpoint. The asynchronous demonstration compares sequential and concurrent simulated waits.

## Architecture and runtime

Routes handle HTTP requests, the service contains business rules, the repository implements the `DeviceRepository` protocol using SQLAlchemy, and the event stages an offline alert. A request-scoped session commits the status and alert together, or rolls both back on failure. The original in-memory repository remains available for isolated service tests. These modules form one deployable modular monolith.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports asynchronous endpoints, such as the simulated probe, while the older WSGI interface is synchronous. The probe's synchronous database lookup runs in a sync dependency on a worker thread before the async wait.

## Request tracing and safe logs

NetPulse writes one JSON object per application event, with fields such as `event`, `level`, `timestamp`, `request_id`, and, for device events, `device_id`. A request ID identifies one HTTP request; a device ID identifies a device across requests. Supply `X-Request-ID` with 1-64 ASCII letters, numbers, underscores, or hyphens; otherwise NetPulse generates an ID. The response returns the accepted or generated ID.

For example, after registering a fresh `RTR-401`, run this command (adjust the port and ID as needed):

```bash
curl -i -X PATCH 'http://127.0.0.1:8003/devices/RTR-401/status' \
  -H 'Content-Type: application/json' -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

Search the server console for `lab-trace-401`. The status change, offline alert, and request completion events share that ID. A repeated offline update does not produce another alert. INFO records normal workflow and completion; WARNING records handled 404/409 domain errors; ERROR records unexpected failures. Business events are emitted while writes are staged, so use the completion status to confirm the transaction succeeded.

Application logs do not include request bodies or query strings. The redaction processor masks exact top-level keys `password`, `token`, `api_key`, `authorization`, and `secret` case-insensitively. This is only a safety net: never log credentials, whole bodies, personal data, or nested sensitive structures. Avoid putting secrets in URL paths. The structured error event contains sanitized stack frames without exception messages; Uvicorn may separately print its own uncaught-exception traceback, so avoid secrets in exception messages and protect server logs as well. Uvicorn startup/access lines remain plain text; `--no-access-log` disables access lines.

For submission, capture the Swagger endpoints, a response with `X-Request-ID`, correlated JSON events, one new alert, the redaction test, passing pytest output, and the Git commit. Do not include real credentials, personal data, or the database file.