# The Sample Kitchen — frontend

Responsive React + TypeScript frontend for the Restaurant Ordering and Billing
System. The Python backend is separate and is not modified by this app.

## Run locally

Requires Node.js 20+ and npm.

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open the local URL printed by Vite (normally http://localhost:5173).

The sample `.env.example` enables mock mode so all screens work without a
running backend. Mock data is in memory and resets when the page is reloaded.
Set `VITE_USE_MOCK=false` in `.env` to use the JSON API, and set
`VITE_API_BASE_URL` to the backend origin (default `http://localhost:5000`).

## Production build

```bash
npm run build
npm run preview
```
