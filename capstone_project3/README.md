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

If port 8000 is in use, add `--port 8002` and open http://127.0.0.1:8002/docs instead. Run from this project directory: `sqlite:///./netpulse.db` is relative to the current working directory. Tables are created at startup. Devices and alerts survive server restarts; the database file is ignored by Git. Never delete an existing database unless its contents are disposable.

## Swagger walkthrough

For the exact counts below, use an empty lab database. Alternatively, use fresh device IDs and adjust the counts for existing records. In Swagger, use **Try it out** and **Execute** for each request:

1. `POST /devices`: submit the following JSON and expect HTTP 201.

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

2. `POST /devices`: register the second device, also expecting HTTP 201.

   ```json
   {
     "device_id": "SW-102",
     "name": "Floor Switch",
     "device_type": "switch",
     "ip_address": "192.168.10.2",
     "status": "online"
   }
   ```

3. `GET /devices/summary`: expect two online devices and types `["router", "switch"]`.
4. `PATCH /devices/{device_id}/status`: enter `RTR-101` and submit `{ "status": "offline" }`. Run `GET /alerts`: expect one alert. Repeat the PATCH and GET; the alert count remains one.
5. `GET /devices/RTR-101/probe`: expect `reachable` and `simulated` to be true. The probe does not change the stored status or alerts.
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

For submission, capture Swagger endpoints, both devices and the summary, one offline alert, records after restart, passing pytest output, and the Git commit. Include this ASGI note; do not submit the database file.