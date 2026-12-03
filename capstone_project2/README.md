# NetPulse

A small device-monitoring API for an architecture exercise. It does not ping devices or use a database. All data is held in memory and is lost when the process restarts; it is not intended for production or multiple workers.

## Setup and run

From this directory, using Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Select the `.venv` interpreter in VS Code. Open http://127.0.0.1:8000/docs for Swagger UI or http://127.0.0.1:8000/openapi.json for the generated contract. Run tests from the project root with `python -m pytest -q`.

If Hands-on 1 is already using port 8000, run `uvicorn app.main:app --reload --port 8001` for this project and open http://127.0.0.1:8001/docs instead.

## Swagger walkthrough

Restart the server for a clean in-memory state. In Swagger, use **Try it out** and **Execute** for each request:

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

2. `PATCH /devices/{device_id}/status`: enter `RTR-101` for the ID and submit `{ "status": "offline" }`. Expect HTTP 200 and status `offline`.
3. `GET /alerts`: expect one alert for `RTR-101`. Repeat the PATCH and GET; the alert count remains one. Registering the same ID again returns HTTP 409. If the ID already exists, restart or use `RTR-102`.

Invalid device types, statuses, and IPv4 addresses return HTTP 422; missing devices return HTTP 404. `GET /health` returns `{"status":"ok"}`.

## Architecture

- Routes validate requests through Pydantic models and translate service errors into HTTP responses.
- The service enforces registration and status-transition rules without HTTP or storage details.
- The repository owns the in-memory device dictionary and alert list, returning copies to callers.
- The event creates a UTC-timestamped alert through the repository when a device changes from online to offline.

These modules run together in one deployable application, making NetPulse a modular monolith. A future database repository can implement the same methods and be injected into `DeviceService`, leaving its business rules unchanged; persistence and concurrency would need their own design. FastAPI generates `/openapi.json` from the route declarations and Pydantic models, and Swagger UI uses that contract to display the API.

For submission, capture the six Swagger endpoints, successful registration, the single alert after two offline updates, and the passing pytest summary; include the layer responsibilities above.

## Hands-on 2

`GET /devices/summary` returns device totals, online and offline counts, and sorted unique device types. `GET /devices/{device_id}/probe` returns a deterministic simulated result after a short asynchronous wait. It does not contact a device, change its status, or create an alert. Missing devices return 404.

To compare three simulated checks sequentially and concurrently, run:

```bash
python -m examples.async_probe_demo
```

For the Hands-on 2 Swagger walkthrough, register `RTR-101` as above and register the following second device:

```json
{
  "device_id": "SW-102",
  "name": "Floor Switch",
  "device_type": "switch",
  "ip_address": "192.168.10.2",
  "status": "online"
}
```

The summary should show two online devices and types `router` and `switch`. Update `RTR-101` to offline twice: the summary should show one online and one offline device, while `/alerts` still contains one alert. Probe `RTR-101` and confirm neither its status nor the alerts change.

The service and event depend on the `DeviceRepository` protocol; the existing in-memory implementation satisfies it structurally. Restarting the process clears all devices and alerts. For submission, capture the eight Swagger endpoints, the workflow results, the async demo and pytest output, and the Hands-on 2 Git commit ID.