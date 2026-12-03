# NetPulse

**Project 6: Hands-on 6.** This stage builds on project 5 with device registration and dashboard search and filters. Analytics is introduced separately in project 7.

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

If port 8000 is in use, add `--port 8005` and open http://127.0.0.1:8005/docs instead. Run from this project directory: `sqlite:///./netpulse.db` is relative to the current working directory. Tables are created at startup. Devices and alerts survive server restarts; the database file is ignored by Git. Do not delete the database for this lab.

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
curl -i -X PATCH 'http://127.0.0.1:8005/devices/RTR-401/status' \
  -H 'Content-Type: application/json' -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

Search the server console for `lab-trace-401`. The status change, offline alert, and request completion events share that ID. A repeated offline update does not produce another alert. INFO records normal workflow and completion; WARNING records handled 404/409 domain errors; ERROR records unexpected failures. Business events are emitted while writes are staged, so use the completion status to confirm the transaction succeeded.

Application logs do not include request bodies or query strings. The redaction processor masks exact top-level keys `password`, `token`, `api_key`, `authorization`, and `secret` case-insensitively. This is only a safety net: never log credentials, whole bodies, personal data, or nested sensitive structures. Avoid putting secrets in URL paths. The structured error event contains sanitized stack frames without exception messages; Uvicorn may separately print its own uncaught-exception traceback, so avoid secrets in exception messages and protect server logs as well. Uvicorn startup/access lines remain plain text; `--no-access-log` disables access lines.

For submission, capture the Swagger endpoints, a response with `X-Request-ID`, correlated JSON events, one new alert, the redaction test, passing pytest output, and the Git commit. Do not include real credentials, personal data, or the database file.

## Hands-on 5: Inventory dashboard

This project contains a snapshot of the previous lab database. To add the 15 demo devices without replacing existing records, run from the project root:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
python -m pytest -q
```

The script skips a row when its name or IP address is already present and reports inserted/skipped counts. Demo IDs are UUID strings; existing IDs and records are not changed. Initially offline demo registrations do not create transition alerts.

`GET /devices` returns all matching records as a list, sorted by ID. Optional query parameters are `status`, `device_type`, case-insensitive name `search`, `limit` (1-100), and `offset` (0 or greater). With an offset but no limit, the page size defaults to 20; with neither, all matches are returned.

Start the backend from the project root on port 8005, then use a second terminal for the React dashboard:

```bash
python -m uvicorn app.main:app --reload --port 8005
```

```bash
cd frontend
npm install
npm run build
VITE_API_TARGET=http://127.0.0.1:8005 npm run dev -- --port 5174
```

Open the Vite URL shown in the terminal. The Vite proxy defaults to port 8000 when `VITE_API_TARGET` is not set. The dashboard fetches the real API and displays the total, online and offline counts and the device table. For evidence, capture the pytest result, both seed runs, a Swagger filter, the populated dashboard, and the frontend build output.

## Hands-on 6: Device management

Use **Add device** in the dashboard to register a device. The API requires a nonblank device ID, a nonblank name, a router/switch/server type, and an IPv4 address. The form registers the device online; duplicate IDs return 409 and invalid input returns 422. Registered devices persist in SQLite.

Search matches device names without regard to case. The status and device-type menus can be combined with search; **Clear filters** restores the full table. Summary cards always reflect the full inventory, including devices hidden by filters. The dashboard does not provide pagination or status editing.

For verification, search for a registered device, combine status and type filters, clear them, and confirm the summary totals do not change. Run `python -m pytest tests/ -q` from the project root and `npm run build` from `frontend/`.
