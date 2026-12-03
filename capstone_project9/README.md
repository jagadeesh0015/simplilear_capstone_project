# NetPulse

**Project 9: Hands-on 9.** This separate FastAPI/React project builds on project 7 with JWT authentication and role-based permissions; it does not use or modify the separate Django project.

NetPulse is a beginner device-monitoring API. It stores devices and alerts in SQLite; it does not contact real devices or use a database server. This is a learning project, not a production monitoring system.

## Setup and run

From this directory, using Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scripts.init_secret
python -m uvicorn app.main:app --reload --port 8007
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead. Select the `.venv` interpreter in VS Code. Open http://127.0.0.1:8007/docs for Swagger UI or http://127.0.0.1:8007/openapi.json for the generated contract. Run tests from the project root with `python -m pytest -q`.

Run from this project directory: `sqlite:///./netpulse.db` is relative to the current working directory. Tables are created at startup. Devices and alerts survive server restarts; the database file is ignored by Git. The copied pre-authentication backup is `backups/pre-auth.db`. Do not delete or submit database files.

## Hands-on 9: Authentication

Choose two different private demo passwords locally, each at least 12 characters. Run the following in your own terminal; password input is hidden and must not be shared in chat or screenshots:

```bash
python -m scripts.configure_demo_passwords
python -m scripts.seed_users
python -m scripts.seed_users
```

The first seed creates missing `admin` and `viewer` accounts; the second skips them without overwriting existing accounts or passwords. The password configuration is stored in the ignored `.env` file. Changing it later does not change already-seeded account passwords. `.env.example` contains placeholders only. `python -m scripts.init_secret` creates a strong random local JWT signing key if none exists; preserve that key or existing tokens will become invalid.

| Route | Anonymous | Viewer | Admin |
| --- | --- | --- | --- |
| `GET /health`, docs, `POST /auth/login` | Allowed | Allowed | Allowed |
| `GET /auth/me`, devices, alerts, analytics, probe | 401 | Allowed | Allowed |
| `POST /devices`, `PATCH /devices/{device_id}/status` | 401 | 403 | Allowed |

Passwords are stored as Argon2 hashes, not reversible encryption. JWTs are signed with HS256, expire after 30 minutes, and contain a user ID, not a password; signing provides integrity, not confidentiality. The server checks the current active user and role on every request. The simulated probe remains read-only. The React app keeps tokens only in memory, so logout or browser refresh returns to login.

The lab uses local HTTP, not HTTPS. There is no MFA, token refresh, immediate revocation, password reset, or production rate limiting. Use HTTPS, managed secrets, and a production security review before deployment. See `SECURITY_ASSESSMENT.md` for verified controls and limitations.

## Swagger walkthrough

After creating local demo accounts, use `POST /auth/login` and Swagger's **Authorize** control to authenticate. Do not capture or share tokens. Use fresh IDs and adjust counts for existing records. In Swagger, use **Try it out** and **Execute** for each request:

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

Send a safe `X-Request-ID` with an authenticated request to correlate events. Never include a bearer token in screenshots or shared commands.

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

Start the backend from the project root on port 8007, then use a second terminal for the React dashboard:

```bash
python -m uvicorn app.main:app --reload --port 8007
```

```bash
cd frontend
npm install
npm run build
VITE_API_TARGET=http://127.0.0.1:8007 npm run dev -- --port 5176
```

Open http://127.0.0.1:5176/. The Vite proxy defaults to port 8000 when `VITE_API_TARGET` is not set. The dashboard fetches the real API only after login and displays the total, online and offline counts and the device table.

## Hands-on 6: Device management

An administrator can use **Add device** and the status selector in the dashboard. Viewers cannot access these controls and the server independently rejects their writes. The API requires a nonblank device ID, a nonblank name, a router/switch/server type, and an IPv4 address. The form registers the device online; duplicate IDs return 409 and invalid input returns 422. Registered devices persist in SQLite.

Search matches device names without regard to case. The status and device-type menus can be combined with search; **Clear filters** restores the full table. Summary cards always reflect the full inventory, including devices hidden by filters. The dashboard does not provide pagination or status editing.

For verification, search for a registered device, combine status and type filters, clear them, and confirm the summary totals do not change. Run `python -m pytest tests/ -q` from the project root and `npm run build` from `frontend/`.

## Hands-on 7: SQLite analytics

`GET /analytics/devices` is read-only. It returns device totals, online/offline counts per type, total alerts, counts for every device (including zero), repeated-alert devices, and up to ten latest alerts, one per device. The dashboard fetches these values from the API and refreshes them after registration or a manual refresh.

Example response (counts depend on the database):

```json
{
  "total_devices": 1,
  "online_count": 0,
  "offline_count": 1,
  "by_type": [
    {"device_type": "router", "online_count": 0, "offline_count": 1},
    {"device_type": "switch", "online_count": 0, "offline_count": 0},
    {"device_type": "server", "online_count": 0, "offline_count": 0}
  ],
  "total_alerts": 2,
  "alerts_by_device": [{"device_id": "RTR-101", "name": "Branch Router", "alert_count": 2}],
  "repeated_alert_devices": [{"device_id": "RTR-101", "name": "Branch Router", "alert_count": 2}],
  "latest_alerts": [{"alert_id": 2, "device_id": "RTR-101", "device_name": "Branch Router", "message": "Device went offline.", "timestamp": "2026-01-01T00:00:00Z"}]
}
```

The SQLite tables are `devices` (`device_id`, `name`, `device_type`, `ip_address`, `status`) and `alerts` (`id`, `device_id`, `message`, `timestamp`). They are associated by `device_id`, without a declared foreign key. Total alerts includes any orphan alert rows; device counts and latest alerts use joins and therefore include only alerts associated with an existing device. Status/type aggregation uses `AND`, `OR`, `COUNT`, `GROUP BY`, and `ORDER BY`; a left join includes devices without alerts, an inner join and `HAVING COUNT(...) > 1` find repeated alerts, and a window-function subquery selects each device's latest alert, breaking timestamp ties by ID.

`EXPLAIN QUERY PLAN` showed the device primary-key index and an automatic covering index for the left join, while grouping and latest-alert ordering used temporary B-trees. No persistent index was added for this small lab dataset; a composite alert index may be worth evaluating with realistic data and migrations later.

To back up the current database and add four marked demo alerts referencing existing devices:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
```

Each run prints its backup path under `backups/`; the second run skips existing demo alerts. To remove only the four marked demo alerts, run `python scripts/seed_demo_alerts.py --cleanup`. Cleanup also creates a backup before writing and never changes devices or unmarked alerts. Stop the server and review any backup before manually restoring it, because restoring replaces the current database.

For evidence, capture the Swagger analytics response, dashboard analytics, both seed runs, pytest and frontend build output, and the Git checkpoint. Do not include the local database, backups, environment files, dependencies, or build outputs in the source archive.

After creating the `hands-on-07` Git tag, generate a ZIP of tracked source from the project root with:

```bash
git archive --format=zip -o NetPulse_HandsOn07_Source.zip hands-on-07
```