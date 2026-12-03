# NetPulse: Hands-on 5 to 7

Each folder is an independent project with its own code, virtual environment, frontend dependencies, and SQLite database. Changes made to one folder do not update the others.

## Project 5: Inventory dashboard

- Folder: `capstone_project5`
- Dashboard: http://127.0.0.1:5173/; API docs: http://127.0.0.1:8004/docs
- Adds the 15-device seed, backend search/filter/pagination, and a React inventory table with total/online/offline cards.
- The dashboard does not yet have Add Device, search/filter controls, or analytics.
- Study `app/routes/devices.py`, `app/services/device_service.py`, `scripts/seed_devices.py`, and `frontend/src/App.tsx`.

## Project 6: Device management

- Folder: `capstone_project6`
- Dashboard: http://127.0.0.1:5174/; API docs: http://127.0.0.1:8005/docs
- Builds on project 5 with an Add Device form, nonblank ID/name validation, and backend-driven search, status, and device-type controls.
- Summary cards still describe the full inventory. There is no analytics view yet.
- Compare `frontend/src/App.tsx` and `app/models.py` with project 5, and inspect the new `frontend/src/DeviceForm.tsx`.

## Project 7: SQLite analytics

- Folder: `capstone_project7`
- Dashboard: http://127.0.0.1:5175/; API docs: http://127.0.0.1:8006/docs
- Builds on project 6 with `GET /analytics/devices`, device distribution bars, repeated-alert and latest-alert views, and a backup-first demo-alert seed.
- Study `app/repositories/analytics_repository.py`, `app/routes/analytics.py`, `frontend/src/Analytics.tsx`, and `scripts/seed_demo_alerts.py`.
- The Hands-on 7 source ZIP and database backups are preserved in this folder.

## Data and history

Project 5's database was left untouched when the projects were separated, so it contains records added in later exercises too. Project 6 uses the pre-demo-alert snapshot; project 7 contains those records plus four demo alerts. The databases are separate copies, not synchronized.

The folders were reconstructed from the existing Hands-on 7 Git checkpoint. Project 5 and 6 have uncommitted changes that remove later-stage features; they are not original historical Git commits. The `hands-on-07` tag and source ZIP preserve the original Hands-on 7 checkpoint.

Each folder's README contains its own setup, test, and run commands. The URLs above work while their respective development servers are running.