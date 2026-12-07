# Container Tracker

A web application for looking up container tracking information published by supported shipping carriers. The application will report only information actually retrieved from a carrier; unavailable fields remain empty, and access restrictions are reported rather than bypassed.

## Architecture

```text
Browser (React + Vite)
        |
        | JSON over HTTP
        v
FastAPI API
  ├── Request validation (ISO 6346 check digit)
  ├── Carrier registry
  │     └── One adapter per implemented carrier
  ├── Carrier access (HTTPX first; Playwright only when needed)
  ├── Extraction and deterministic verification
  ├── Tracking history (SQLite for local development; PostgreSQL later)
  └── Optional local Ollama assistance for ambiguous layouts only
```

The browser sends the container ID and shipping company name. The backend validates the ID, matches the name deterministically, resolves a configured HTTPS URL on an approved carrier domain, and selects that carrier's adapter. AI is not used for name matching, and shipment details are returned only when a live adapter actually retrieves them.

## Project layout

```text
frontend/                 React and Vite application
  src/
    components/
    pages/
    services/
    hooks/
    assets/
    styles/
backend/                  FastAPI application
  app/
    agents/
    api/
    carriers/
    core/
    database/
    models/
    schemas/
    services/
    validators/
  tests/
```

## Step 1: Prepare the development environment

Install these tools on Windows before continuing:

- Visual Studio Code
- Node.js LTS (includes npm)
- Python 3.11 or newer
- Git for Windows

Close and reopen VS Code after installing them. In the VS Code terminal, verify the installations:

```powershell
node --version
npm.cmd --version
python --version
git --version
```

Create and activate the backend virtual environment from the project root:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip --version
```

If PowerShell blocks activation, use this for the current terminal only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
backend\.venv\Scripts\Activate.ps1
```

Expected result: each version command prints a version, and the activated terminal prompt begins with `(.venv)`. No Python or npm packages are installed in this setup step.

## Development status

The registry contains CMA CGM, Hapag-Lloyd, and the existing Evergreen integration. CMA CGM and Hapag-Lloyd currently support name recognition and URL resolution only; their Playwright lookup adapters are not implemented. A prepared request from either carrier is explicitly marked as prepared and contains no shipment details. Evergreen retains its HTTPX integration.

Official-page access was checked on 2026-12-07:

- Evergreen's official ShipmentLink page loaded and displayed its Cargo Tracking form; the published example returned no shipment information. URL verification does not imply a successful shipment lookup.
- CMA CGM's configured URL is on `www.cma-cgm.com`, but the page returned an access-verification challenge (HTTP 403 through the checked fetch path). It is marked `access_restricted`.
- Hapag-Lloyd's official tracking entry redirected to `www.hapag-lloyd.com/solutions/tracking/`; the page then presented a browser-verification challenge. It is also marked `access_restricted`.

The CMA CGM and Hapag-Lloyd URLs are therefore resolved only to configured official-domain pages; neither is represented as an automated, verified tracking workflow. The app does not bypass access controls.

## Step 2: Run the frontend and backend

The form accepts a container ID and shipping company name. Its carrier-name suggestions come from the backend registry; a user can also type a name directly. The backend validates the ISO 6346 check digit before resolution.

### Start the backend

From the project root, open a VS Code terminal and run:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Set-Location backend
python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; its interactive documentation is at `http://127.0.0.1:8000/docs`.

### Start the frontend

Open a second VS Code terminal at the project root:

```powershell
Set-Location frontend
npm.cmd install
npm.cmd run dev
```

Open the local address printed by Vite (normally `http://localhost:5173`). The Vite development server forwards `/api` requests to the local FastAPI server.

Do not open `frontend\index.html` directly in a browser (`file:///...`). React's modules and the `/api` proxy need to be served by Vite. In VS Code, `Ctrl+Shift+B` runs the configured frontend task after dependencies are installed.

### Run the backend tests

In another terminal:

```powershell
Set-Location backend
.venv\Scripts\Activate.ps1
python -m pytest -q
```

The tests cover ISO 6346 validation, name aliases, URL allowlisting, API resolution, extraction, and explicit no-result/challenge handling. They do not make live carrier requests.

## Automatic carrier identification

### Files used

- `backend\app\carriers\registry.py` — names, aliases, official sites, tracking URLs, adapter names, support status, approved domains, and URL-check metadata.
- `backend\app\carriers\normalizer.py` and `identifier.py` — deterministic, exact alias matching.
- `backend\app\carriers\url_resolver.py` — HTTPS and exact-host validation; user-supplied URLs are not accepted.
- `backend\app\carriers\adapters\cma_cgm.py` and `hapag_lloyd.py` — separate adapter placeholders for future Playwright automation.
- `backend\app\agents\coordinator.py` and `backend\app\api\routes.py` — ISO validation, carrier resolution, adapter selection, and prepared responses.
- `frontend\src\App.jsx` and `frontend\src\services\api.js` — company-name input, suggestions, and result messaging.

### Resolve a company from PowerShell

With FastAPI running, try:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/carriers/resolve/Hapag%20Lloyd"
```

Expected: `success` is `True`, `carrier_name` is `Hapag-Lloyd`, and the URL is on the official Hapag-Lloyd domain. The response also reports `url_verification_status` and `last_url_verification_date`.

An unsupported name returns `success: False` with `UNSUPPORTED_CARRIER`. The tracking endpoint accepts the company name directly:

```powershell
$body = @{ container_id = "ABCU1234560"; shipping_company = "CMA CGM" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/track" -Method Post -ContentType "application/json" -Body $body
```

For CMA CGM or Hapag-Lloyd, expect `request_status: prepared` and a message that no shipment lookup was performed. These responses confirm company/URL resolution only; they do not claim a tracking result. Evergreen continues to use its existing live adapter when a real valid container is submitted.

### Troubleshooting

- If the page URL begins with `file:///`, start Vite and open `http://localhost:5173` instead.
- If the page says the backend is unavailable, install Python 3.11 or newer, then start the FastAPI server using the backend instructions above.
- CMA CGM, Hapag-Lloyd, and Evergreen are offered as names. CMA CGM and Hapag-Lloyd are resolution-only until their tracking workflows can be accessed and tested.
